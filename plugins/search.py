"""Plugin: curated public-term literature search (local bibliography + optional online)."""

from __future__ import annotations

import json
import re
import subprocess
from html import unescape
from urllib.parse import urlencode
from urllib.request import urlopen

from plugins import PluginResult, RunContext
from plugins.skills import SkillIndex

TERMS = {
    "insulin": "insulin secretion",
    "glucagon": "glucagon secretion",
    "glucose": "glucose stimulation",
    "kcl": "potassium chloride",
    "perifusion": "perifusion",
    "heterogeneity": "donor heterogeneity",
    "calcium": "calcium dynamics",
    "t1d": "type 1 diabetes",
    "content": "insulin content",
    "normalization": "normalization",
    "variability": "reproducibility",
    "purity": "islet purity",
    "viability": "islet viability",
    "discordance": "discordance",
    "confounding": "confounding",
    "negative": "no association",
    "composition": "islet cell composition",
    "alpha": "alpha cells",
    "beta": "beta cells",
    "kinetics": "secretion kinetics",
    "assay": "measurement variability",
}


def public_query(terms: list[str]) -> str:
    if (
        not isinstance(terms, list)
        or not 1 <= len(terms) <= 3
        or not all(isinstance(t, str) and t in TERMS for t in terms)
    ):
        raise ValueError("Use one to three public vocabulary keys")
    return "human islets " + " ".join(TERMS[t] for t in terms)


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
    keywords = set(query.lower().split()) - {"human", "islets"}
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
                score = len(keywords.intersection(re.findall("[a-z]+", line.lower())))
                if score and re.search(r"\b(human|donors?)\b", line, re.I):
                    score += 2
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
            query='SRC:MED AND HAS_ABSTRACT:Y AND (TITLE_ABS:"human islets" OR '
            'TITLE_ABS:"human pancreatic islets") AND ('
            + query.removeprefix("human islets ")
            + ")",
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
        doi = ""
        pmid = ""
        pmcid = ""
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


def search(terms: list[list[str]], index: SkillIndex, online: bool = False, limit: int = 3) -> dict:
    if not 1 <= limit <= 5:
        raise ValueError("Expected 1–5 hits per source")
    papers, log = [], []
    providers = {"paperclip": _paperclip, "europepmc": _europe} if online else {}
    for query in [public_query(keys) for keys in terms]:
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
            "Put 1 to 3 space-separated public vocabulary keys from: "
            f"{', '.join(sorted(TERMS))}. Mode: {mode}."
        )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        raw = body.strip().splitlines()[0].strip() if body.strip() else ""
        keys = [tok.strip().lower() for tok in re.split(r"[\s,]+", raw) if tok.strip()]
        result = search([keys], self.index, online=self.online, limit=self.limit)
        papers = result["papers"]
        if not papers:
            warns = [w for s in result["searches"] for w in s.get("warnings", [])]
            out = f"No papers found for terms={keys}. Warnings={warns}"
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
            meta=dict(query=" ".join(keys), online=self.online, n_papers=len(papers)),
        )
