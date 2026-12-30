"""Plugin: unified progressive-disclosure registry for skills/research and skills/pancreas."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from config import MODALITY_SKILLS, SKILLS_DIR
from plugins import PluginResult, RunContext


@dataclass(frozen=True)
class SkillEntry:
    name: str
    group: str  # "research" | "pancreas" | custom subfolder
    description: str
    path: Path
    references: tuple[str, ...] = ()
    scripts: tuple[str, ...] = ()


def _parse_frontmatter(text: str) -> tuple[str, str, str]:
    """Return (name, description, body) from a SKILL.md with YAML frontmatter."""
    if not text.startswith("---"):
        return "", "", text.strip()
    parts = text.split("---", 2)
    if len(parts) < 3:
        return "", "", text.strip()
    header, body = parts[1], parts[2].strip()
    name, desc = "", ""
    for line in header.splitlines():
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip().strip("\"'")
        elif line.startswith("description:"):
            desc = line.split(":", 1)[1].strip().strip("\"'")
    return name, desc, body


def _short_desc(desc: str, limit: int = 120) -> str:
    first = re.split(r"(?<=[.!?])\s+", desc.strip(), maxsplit=1)[0]
    return first if len(first) <= limit else first[: limit - 1].rsplit(" ", 1)[0] + "…"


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
        "scrna": "single cell rna beta alpha",
        "spatial": "histology imc codex st",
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
    """Unified discovery and full-text search index over skills/."""

    def __init__(self, root: Path = SKILLS_DIR) -> None:
        self.root = Path(root).resolve()
        self.entries: dict[str, SkillEntry] = {}
        self.blocks: dict[str, list[tuple[int, str, str, set[str], set[str]]]] = {}
        self.literature_paths: list[str] = []

        # 1. Auto-discover every SKILL.md under skills/
        for skill_md in sorted(self.root.rglob("SKILL.md")):
            raw = skill_md.read_text(encoding="utf-8")
            name, desc, _ = _parse_frontmatter(raw)
            name = name or skill_md.parent.name
            rel_parts = skill_md.relative_to(self.root).parts
            group = rel_parts[0] if len(rel_parts) >= 2 else "general"
            refs = tuple(
                p.relative_to(self.root).as_posix()
                for p in sorted((skill_md.parent / "references").glob("*.md"))
            )
            scripts = tuple(
                p.relative_to(self.root).as_posix()
                for p in sorted((skill_md.parent / "scripts").glob("*.py"))
            )
            self.entries[name] = SkillEntry(
                name=name,
                group=group,
                description=desc,
                path=skill_md,
                references=refs,
                scripts=scripts,
            )

        # 2. Index all markdown files (SKILL.md, references/, _inventory/, _literature/)
        for md in sorted(self.root.rglob("*.md")):
            if md.name == "README.md":
                continue
            rel = md.relative_to(self.root).as_posix()
            raw = md.read_text(encoding="utf-8")
            self.blocks[rel] = [
                (line, title, part, _terms(part), _terms(title))
                for line, title, part in _parts(raw, rows=(md.name != "SKILL.md"))
            ]
            if "/_literature/" in f"/{rel}":
                self.literature_paths.append(rel)

        # Also read manifest metadata if present (e.g. skills/pancreas/manifest.json)
        manifest_p = self.root / "pancreas" / "manifest.json"
        self.manifest = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.is_file() else {}

    def names(self, group: str | None = None) -> tuple[str, ...]:
        items = [e.name for e in self.entries.values() if group is None or e.group == group]
        return tuple(sorted(items))

    def load_skill(self, name: str) -> tuple[str, str]:
        """Return (formatted body + ref listing, sha256) for one skill."""
        if name not in self.entries:
            raise KeyError(f"Unknown skill: {name}")
        entry = self.entries[name]
        raw_bytes = entry.path.read_bytes()
        _, _, body = _parse_frontmatter(raw_bytes.decode("utf-8"))
        out = f"## {entry.name}\n{body}"
        if entry.references:
            out += "\n\nReferences (open via ```skill``` with exact path):\n" + "\n".join(
                f"- {r}" for r in entry.references
            )
        return out, hashlib.sha256(raw_bytes).hexdigest()

    def read_reference(self, rel_path: str) -> str:
        """Read a specific markdown reference safely inside skills/."""
        cleaned = rel_path.strip().lstrip("/")
        candidate = (self.root / cleaned).resolve()
        if not candidate.is_relative_to(self.root) or not candidate.is_file() or candidate.suffix != ".md":
            raise ValueError(f"Reference not found inside skills/: {rel_path}")
        return candidate.read_text(encoding="utf-8")

    def search(self, query: str, paths: list[str] | None = None, limit: int = 4) -> list[dict]:
        terms = _terms(query)
        hits = []
        for path in self.blocks if paths is None else paths:
            if path not in self.blocks:
                continue
            for line, title, body, words, head in self.blocks[path]:
                score = len(words & terms) * 3 + len(head & terms)
                if score:
                    hits.append(dict(path=path, line=line, title=title, text=body, score=score))
        return sorted(hits, key=lambda h: -h["score"])[:limit]


class SkillsPlugin:
    name = "skill"

    def __init__(self, index: SkillIndex | None = None, *, modality: str | None = None) -> None:
        self.index = index or SkillIndex()
        self.modality = modality
        recommended = set(MODALITY_SKILLS.get(modality, ())) if modality else set()
        catalog = []
        for e in sorted(self.index.entries.values(), key=lambda x: (x.group != "research", x.name not in recommended, x.name)):
            tag = " [active modality]" if e.name in recommended else ""
            catalog.append(f"  * {e.name} ({e.group}{tag}): {_short_desc(e.description)}")
        self.prompt_hint = (
            "Put ONE skill name, a reference path (e.g. pancreas/.../references/file.md), "
            "or a short search query to inspect local methods, QC rules, and references.\n"
            "Available skills:\n" + "\n".join(catalog)
        )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        q = body.strip().splitlines()[0].strip() if body.strip() else ""
        if not q:
            raise ValueError("Provide a skill name, reference path, or search query inside ```skill```.")
        if q in self.index.entries:
            out, digest = self.index.load_skill(q)
            meta = dict(mode="skill", query=q, sha256=digest[:12])
        elif q.endswith(".md"):
            out = self.index.read_reference(q)
            meta = dict(mode="reference", query=q[:200])
        else:
            hits = self.index.search(q, limit=4)
            if not hits:
                out = f"No skill reference hits for: {q}"
            else:
                out = "\n\n".join(
                    f"[{i}] {h['path']}:{h['line']} {h['title']}\n{h['text'][:600]}"
                    for i, h in enumerate(hits, 1)
                )
            meta = dict(mode="search", query=q[:200], n_hits=len(hits))
        return PluginResult(
            observation=f"Step {ctx.step}, skill result:\n{out[:3800]}",
            ok=True,
            meta=meta,
        )
