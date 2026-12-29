"""Lightweight loader for pancreas_analysis_skills SKILL.md files."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from config import MODALITY_SKILLS, SKILLS_DIR
from core.schema import sha256_file, sha256_json, sha256_text


@dataclass(frozen=True)
class SkillDoc:
    name: str
    role: str
    path: Path
    description: str
    body: str


def _parse_frontmatter(text: str) -> tuple[str, str]:
    """Return (description, body) from a markdown file with optional YAML frontmatter."""
    if not text.startswith("---"):
        return "", text.strip()
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "", text.strip()
    header, body = parts[1], parts[2].strip()
    desc = ""
    for line in header.splitlines():
        if line.startswith("description:"):
            desc = line.split(":", 1)[1].strip()
            break
    return desc, body


def list_skills(skills_dir: Path = SKILLS_DIR) -> dict[str, dict]:
    manifest = json.loads((skills_dir / "manifest.json").read_text(encoding="utf-8"))
    return {entry["name"]: entry for entry in manifest.get("skills", [])}


def load_skill(name: str, skills_dir: Path = SKILLS_DIR) -> SkillDoc:
    registry = list_skills(skills_dir)
    if name not in registry:
        raise KeyError(f"Unknown skill: {name} (available: {sorted(registry)})")
    entry = registry[name]
    entry_path = skills_dir / entry["entry_file"]
    desc, body = _parse_frontmatter(entry_path.read_text(encoding="utf-8"))
    return SkillDoc(
        name=name,
        role=entry.get("role", ""),
        path=entry_path,
        description=desc,
        body=body,
    )


def load_skills_for_modality(
    modality: str,
    skills_dir: Path = SKILLS_DIR,
) -> list[SkillDoc]:
    names = MODALITY_SKILLS.get(modality, ("pancreas-analysis-router",))
    return [load_skill(n, skills_dir=skills_dir) for n in names]


def format_skills_prompt(skills: list[SkillDoc]) -> str:
    if not skills:
        return ""
    blocks = [f"### Skill: {s.name}\n{s.body}" for s in skills]
    return "## Attached Domain Skills\n\n" + "\n\n".join(blocks)


def _terms(text):
    words = set(re.findall(r"[a-z][a-z0-9]{2,}", text.lower()))
    for key, extra in {
        "g167": "glucose insulin perifusion",
        "kcl": "calcium depolarization",
        "ocr": "oxygen consumption oxyled",
        "aab": "autoantibody staging",
        "ca_": "calcium fura",
        "peptide": "cpeptide secretion",
        "v_ins": "vanderbilt hipp",
        "gcg": "glucagon",
        "ins_": "insulin perifusion",
        "patch": "electrophysiology",
        "purity": "isolation viability",
    }.items():
        if key in text.lower():
            words.update(extra.split())
    return words - set("the with this for from and are all each choose question not data".split())


def _parts(text, rows=False):
    """Complete heading sections, or atomic reference paragraphs and table records."""
    title = ""
    buf = []
    start = 1
    lines = text.splitlines()
    for line_no, line in enumerate(lines + ["# END"], 1):
        heading = line.startswith("#")
        if heading or (rows and (not line.strip() or line.startswith("|"))):
            if buf and any(s.strip() for s in buf):
                yield start, title, "\n".join(buf).strip()
            buf = []
            if heading:
                title = line.strip()
            elif line.startswith("|") and not re.fullmatch(r"[| :\-]+", line):
                yield line_no, title, line
            continue
        if not buf:
            start = line_no
        buf.append(line)


class SkillIndex:
    """In-memory full-text catalog of the manifest, with source and content provenance."""

    def __init__(self, root=SKILLS_DIR):
        self.root = Path(root)
        manifest = json.loads((self.root / "manifest.json").read_text())
        self.version = manifest["version"]
        self.release = manifest["source_release"]
        self.entries = {s["name"]: s for s in manifest["skills"]}
        self.text = {}
        self.blocks = {}
        paths = manifest["literature_inventories"] + manifest["source_inventories"]
        for entry in self.entries.values():
            paths.extend([entry["entry_file"], *entry["references"]])
        scripts = [p for s in self.entries.values() for p in s["scripts"]]
        self.hashes = {p: sha256_file(self.root / p) for p in [*paths, *scripts, "manifest.json"]}
        self.digest = sha256_json(self.hashes)
        for path in paths:
            raw = (self.root / path).read_text()
            self.text[path] = raw
            self.blocks[path] = [
                (line, title, part, _terms(part), _terms(title))
                for line, title, part in _parts(raw, rows=not path.endswith("SKILL.md"))
            ]

    def search(self, query, paths=None, limit=6):
        terms = _terms(query)
        hits = []
        for path in self.blocks if paths is None else paths:
            for line, title, body, words, head in self.blocks[path]:
                score = len(words & terms) * 3 + len(head & terms)
                if score:
                    hits.append(dict(path=path, line=line, title=title, text=body, score=score))
        return sorted(hits, key=lambda h: -h["score"])[:limit]

    def context(self, skills, query, compact=False):
        sections = []
        refs = []
        chunks = [
            "## Domain methods. Use as reference, not as observations of this donor. "
            "Only call methods explicitly available in this task. Distinguish HPAP-native "
            "from community benchmarks. Keep returned choices and JSON schema as requested."
        ]
        terms = _terms(query)
        for skill in skills:
            entry = self.entries[skill.name]
            path = entry["entry_file"]
            if not compact:
                chunks.append(f"### {skill.name}\n{skill.body}")
                sections.append(dict(path=path, mode="full_body", characters=len(skill.body)))
            else:
                blocks = self.blocks[path]
                required = {
                    i
                    for i, (_, title, *_) in enumerate(blocks)
                    if re.search(
                        r"^#+ (Rule [1-5]:|Hard |Global Constraints|.*Pre-Flight|4\. Standard Execution)",
                        title,
                        re.I,
                    )
                }
                ranked = sorted(
                    range(len(blocks)),
                    key=lambda i: -(len(terms & blocks[i][3]) + 2 * len(terms & blocks[i][4])),
                )
                for i in sorted(required | set(ranked[:1])):
                    line, title, body, *_ = blocks[i]
                    chunks.append(f"### {skill.name}\n{title}\n{body}")
                    sections.append(dict(path=path, mode="section", title=title, line=line))
            for path in entry["references"]:
                count = 1 if compact or skill.role == "entrypoint_router" else 2
                refs.extend(self.search(query, [path], count))
        # Cross-modality references when the question names a peer endpoint or covariate.
        peer_paths = []
        for mode, keys in (
            ("clinical", {"hba1c", "bmi", "peptide", "aab", "ancestry", "clinical"}),
            ("physiology", {"g167", "kcl", "ocr", "perifusion", "calcium", "physiology"}),
            ("scrna", {"scrna", "pseudobulk", "smartseq", "patch"}),
            ("epigenomics", {"atac", "methylation", "coloc", "finemap"}),
            ("immune", {"pbmc", "spleen", "pln", "tetramer"}),
            ("spatial", {"codex", "imc", "histology", "spatial"}),
        ):
            name = MODALITY_SKILLS[mode][-1]
            if name not in {s.name for s in skills} and keys & terms:
                peer_paths.extend(self.entries[name]["references"])
        refs.extend(self.search(query, peer_paths, 1 if compact else 3))
        for i, ref in enumerate(refs, 1):
            ref["id"] = f"R{i}"
            chunks.append(f"[R{i}] {ref['path']}:{ref['line']} {ref['title']}\n{ref['text']}")
        content = "\n\n".join(chunks)
        return content, dict(
            version=self.version,
            release=self.release,
            package_sha256=self.digest,
            mode="sections" if compact else "full_body",
            entries=sections,
            references=refs,
            context_sha256=sha256_text(content),
            characters=len(content),
        )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Search complete local skills, references and inventories."
    )
    parser.add_argument("query")
    args = parser.parse_args()
    print(json.dumps(SkillIndex().search(args.query), indent=2, ensure_ascii=False))


def match_reference(obj, receipt):
    """Check source identity and literal excerpt only, never certify a model inference."""
    key = obj.get("method_ref")
    ref = next((r for r in receipt.get("references", []) if r["id"] == key), None)
    quote = obj.get("method_quote")
    if not key:
        return {"method_ref": None, "citation_status": "none"}
    if (
        not ref
        or not isinstance(quote, str)
        or len(quote.strip()) < 12
        or quote.strip() not in ref["text"]
    ):
        return {"method_ref": None, "citation_status": "unmatched"}
    use = str(obj.get("method_use", ""))
    names = re.findall(r"[a-zA-Z0-9_-]+\.md\b", use)
    if any(name != Path(ref["path"]).name for name in names):
        return {"method_ref": None, "citation_status": "mismatched_document"}
    return {
        "method_ref": key,
        "method_quote": quote.strip(),
        "method_use_unverified": use,
        "citation_status": "excerpt_matched",
        "source_path": ref["path"],
        "source_line": ref["line"],
    }
