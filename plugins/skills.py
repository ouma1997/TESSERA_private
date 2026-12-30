"""Plugin: lookup general research_skills and domain pancreas_analysis_skills."""

from __future__ import annotations

import json
import re
from pathlib import Path

import research_skills
from config import SKILLS_DIR
from plugins import PluginResult, RunContext


def _terms(text: str) -> set[str]:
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
        "purity": "isolation viability",
    }.items():
        if key in text.lower():
            words.update(extra.split())
    return words - set("the with this for from and are all each choose question not data".split())


def _parts(text: str, rows: bool = False):
    title, buf, start = "", [], 1
    for line_no, line in enumerate(text.splitlines() + ["# END"], 1):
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
    """In-memory full-text index of pancreas_analysis_skills."""

    def __init__(self, root: Path = SKILLS_DIR) -> None:
        self.root = Path(root)
        manifest = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        self.entries = {s["name"]: s for s in manifest["skills"]}
        self.blocks: dict[str, list[tuple[int, str, str, set[str], set[str]]]] = {}
        paths = manifest["literature_inventories"] + manifest["source_inventories"]
        for entry in self.entries.values():
            paths.extend([entry["entry_file"], *entry["references"]])
        for path in paths:
            raw = (self.root / path).read_text(encoding="utf-8")
            self.blocks[path] = [
                (line, title, part, _terms(part), _terms(title))
                for line, title, part in _parts(raw, rows=not path.endswith("SKILL.md"))
            ]

    def read_skill(self, name: str) -> str:
        entry = self.entries[name]
        raw = (self.root / entry["entry_file"]).read_text(encoding="utf-8")
        body = raw.split("---", 2)[2].strip() if raw.startswith("---") and len(raw.split("---", 2)) == 3 else raw.strip()
        return f"## {name}\n{body}"

    def search(self, query: str, paths: list[str] | None = None, limit: int = 4) -> list[dict]:
        terms = _terms(query)
        hits = []
        for path in self.blocks if paths is None else paths:
            for line, title, body, words, head in self.blocks[path]:
                score = len(words & terms) * 3 + len(head & terms)
                if score:
                    hits.append(dict(path=path, line=line, title=title, text=body, score=score))
        return sorted(hits, key=lambda h: -h["score"])[:limit]


class SkillsPlugin:
    name = "skill"

    def __init__(self, index: SkillIndex | None = None) -> None:
        self.index = index or SkillIndex()
        self.prompt_hint = (
            f"Put ONE research skill name ({', '.join(research_skills.NAMES)}), "
            f"domain skill name ({', '.join(sorted(self.index.entries))}), "
            "or short topic query to read local methods and references."
        )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        q = body.strip().splitlines()[0].strip() if body.strip() else ""
        if not q:
            raise ValueError("Provide a skill name or search query inside ```skill```.")
        if q in research_skills.NAMES:
            text, _ = research_skills.load((q,))
            out = text[:3500]
        elif q in self.index.entries:
            out = self.index.read_skill(q)[:3500]
        else:
            hits = self.index.search(q, limit=4)
            if not hits:
                out = f"No skill reference hits for: {q}"
            else:
                out = "\n\n".join(
                    f"[{i}] {h['path']}:{h['line']} {h['title']}\n{h['text'][:600]}"
                    for i, h in enumerate(hits, 1)
                )[:3500]
        return PluginResult(
            observation=f"Step {ctx.step}, skill result:\n{out}",
            ok=True,
            meta=dict(query=q[:200]),
        )
