"""General literature search plugin (local bibliography + optional online)."""

from __future__ import annotations

import json
import re
import subprocess
from html import unescape
from urllib.parse import urlencode
from urllib.request import urlopen

from plugins import PluginResult, RunContext
from plugins.skills import SkillIndex

_BLOCKED_ID_RE = re.compile(r"\b(hpap|npod|rrid|unos|ssn|mrn|dob|patient_name|donor_id)\b", re.I)
_BLOCKED_NUM_RE = re.compile(r"(\d+\.\d+|\b\d{3,}\b|[A-Za-z]+[-_]\d{2,})")
_ALLOWED_QUERY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 +\-]{1,99}$")


def sanitize_query(raw: str) -> str:
    """Allow short biomedical queries (e.g. T1D, HbA1c, CD3) while blocking IDs, floats, and paths."""
    q = re.sub(r"\s+", " ", (raw or "").strip())
    if not q or len(q) > 100:
        raise ValueError("Search query must be 2–100 characters.")
    if not _ALLOWED_QUERY_RE.fullmatch(q):
        raise ValueError("Use plain biomedical terms only (letters, short marker digits, spaces, hyphens).")
    if _BLOCKED_ID_RE.search(q) or _BLOCKED_NUM_RE.search(q):
        raise ValueError("Search query cannot contain donor/sample IDs, decimals, or multi-digit numbers.")
    words = q.split()
    if not 1 <= len(words) <= 10:
        raise ValueError("Use 1 to 10 search terms.")
    return q


def _paper(source, title, doi, pmid, pmcid, passages):
    doi = (doi or "").strip().lower().removeprefix("https://doi.org/")
    pmid = str(pmid or "")
    pmcid = pmcid or ""
    if not re.fullmatch(r"10\.\d{4,9}/[^\s]+", doi):
        doi = ""
    if not pmid.isdigit():
        pmid = ""
    if not re.fullmatch(r"PMC\d+", pmcid):
        pmcid = ""
    if not title or not passages or not (doi or pmid or pmcid):
        return None
    url = (
        f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
        if pmcid
        else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        if pmid
        else f"https://doi.org/{doi}"
    )
    return dict(title=title, doi=doi, pmid=pmid, pmcid=pmcid, url=url, sources=[source], passages=passages)


def _cli(*args: str) -> str:
    return subprocess.run(
        ["paperclip", *args],
        check=True,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=25,
    ).stdout


def _paperclip(query: str, limit: int, warnings: list[str]):
    hits = _cli("search", "-s", "pmc", "--all", "-n", str(limit), query)
    ids = re.findall(r"^\s*(PMC\d+)\s*·", hits, re.M)
    if not ids and not re.search(r"(Found 0 |No (results|papers))", hits, re.I):
        raise ValueError("Unexpected Paperclip search format")
    keywords = set(re.findall(r"[a-z0-9]+", query.lower()))
    for pmc in list(dict.fromkeys(ids))[:limit]:
        base = f"/papers/{pmc}"
        try:
            meta = json.loads(_cli("cat", base + "/meta.json"))
            if meta.get("pmc_id") != pmc:
                raise ValueError("Mismatched paper")
        except (OSError, subprocess.SubprocessError, ValueError) as err:
            warnings.append(f"{pmc} metadata: {type(err).__name__}")
            continue
        passages = {"abstract": meta["abstract"]} if meta.get("abstract") else {}
        try:
            body = _cli("cat", "--full", base + "/content.lines")
            lines = []
            for num, line in re.findall(r"^L(\d+): (.+)$", body, re.M):
                if line.strip().lower() in ("references", "bibliography"):
                    break
                score = len(keywords.intersection(re.findall(r"[a-z0-9]+", line.lower())))
                if score and len(line) >= 80 and not re.match(r"^\d+\.", line):
                    lines.append((score, "L" + num, line))
            for _, key, line in sorted(lines, key=lambda row: -row[0])[:2]:
                passages[key] = line
        except (OSError, subprocess.SubprocessError) as err:
            warnings.append(f"{pmc} text: {type(err).__name__}")
        yield _paper("paperclip", meta.get("title"), meta.get("doi"), meta.get("pmid"), pmc, passages)


def _europe(query: str, limit: int, warnings: list[str]):
    params = urlencode(
        dict(
            query=f"SRC:MED AND HAS_ABSTRACT:Y AND ({query})",
            format="json",
            resultType="core",
            pageSize=limit,
        )
    )
    with urlopen("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + params, timeout=15) as resp:
        records = json.load(resp)["resultList"].get("result", [])
    for row in records:
        abstract = unescape(re.sub("<[^>]+>", " ", row.get("abstractText") or "")).strip()
        if abstract:
            yield _paper("europepmc", row.get("title"), row.get("doi"), row.get("pmid"), row.get("pmcid"), {"abstract": abstract})


def _skills_lit(query: str, limit: int, index: SkillIndex):
    paths = index.literature_paths or None
    count = 0
    for hit in index.search(query, paths=paths, limit=100):
        row = hit["text"].strip("|").split("|")
        if len(row) < 6:
            continue
        doi, pmid, pmcid = "", "", ""
        for cell in row:
            c = cell.strip(" `")
            if not doi:
                m_doi = re.search(r"10\.\d{4,9}/[^\s`|,)]+", c)
                if m_doi:
                    doi = m_doi.group(0)
            if not pmid:
                m_pm = re.search(r"PMID[:\s]*(\d+)", c)
                if m_pm:
                    pmid = m_pm.group(1)
            if not pmcid:
                m_pmc = re.search(r"PMC\d+", c)
                if m_pmc:
                    pmcid = m_pmc.group(0)
        if not (doi or pmid or pmcid):
            continue
        key = f"{hit['path']}#L{hit['line']}"
        title = " ".join(s.strip(" `*") for s in row[:3])
        yield _paper("skills", title, doi, pmid, pmcid, {key: hit["text"]})
        count += 1
        if count >= limit:
            break


def search(queries: list[str], index: SkillIndex, online: bool = False, limit: int = 3) -> dict:
    if not 1 <= limit <= 5:
        raise ValueError("Expected 1–5 hits per source")
    cleaned = [sanitize_query(q) for q in queries]
    papers, log = [], []
    providers = {"paperclip": _paperclip, "europepmc": _europe} if online else {}
    for query in cleaned:
        for name, provider in {**providers, "skills": _skills_lit}.items():
            warnings: list[str] = []
            entry = dict(query=query, source=name, hits=[], warnings=warnings)
            log.append(entry)
            try:
                for paper in provider(query, limit, index if name == "skills" else warnings):
                    if not paper:
                        continue
                    found = next((p for p in papers if any(p[k] and p[k] == paper[k] for k in ("doi", "pmid", "pmcid"))), None)
                    if found is None:
                        found = dict(paper, id=f"P{len(papers) + 1}")
                        papers.append(found)
                    else:
                        if name not in found["sources"]:
                            found["sources"].append(name)
                        for k in ("doi", "pmid", "pmcid"):
                            found[k] = found[k] or paper[k]
                        for k, passage in paper["passages"].items():
                            found["passages"].setdefault(k, passage)
                    entry["hits"].append(found["id"])
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as err:
                warnings.append(type(err).__name__)
    return dict(papers=papers, searches=log)


class SearchPlugin:
    name = "search"

    def __init__(self, index: SkillIndex | None = None, *, online: bool = False, limit: int = 3) -> None:
        self.index = index or SkillIndex()
        self.online = online
        self.limit = limit
        mode = "online+local" if online else "local bibliography only"
        self.prompt_hint = (
            "Put a short biomedical search query (1–10 plain terms, e.g. 'T1D insulitis CD3' "
            "or 'human islets insulin perifusion'; no donor IDs, decimals, or paths). "
            f"Mode: {mode}."
        )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        raw = body.strip().splitlines()[0].strip() if body.strip() else ""
        query = sanitize_query(raw)
        result = search([query], self.index, online=self.online, limit=self.limit)
        papers = result["papers"]
        if not papers:
            warns = [w for s in result["searches"] for w in s.get("warnings", [])]
            out = f"No papers found for query='{query}'. Warnings={warns}"
        else:
            lines = []
            for p in papers[:4]:
                ident = p.get("pmcid") or (f"PMID:{p['pmid']}" if p.get("pmid") else p.get("doi"))
                passage = next(iter(p["passages"].values()), "")[:400]
                lines.append(f"[{p['id']}] {p['title']} ({ident}, sources={p['sources']})\n  {passage}")
            out = "\n\n".join(lines)[:3500]
        return PluginResult(
            observation=f"Step {ctx.step}, search result:\n{out}",
            ok=True,
            meta=dict(query=query, online=self.online, n_papers=len(papers)),
        )
