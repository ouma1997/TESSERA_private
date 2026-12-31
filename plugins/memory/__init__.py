"""Episode memory managed by the host at the start and end of each run."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from core.artifacts import save_json, sha256_file
from plugins.memory.plugin import MemoryPlugin, load_staged_drafts
from plugins.memory.store import MemoryStore

__all__ = [
    "MemoryPlugin",
    "MemoryStore",
    "NOTE_PROMPT",
    "load_staged_drafts",
    "recall",
    "save",
    "validate_note",
]

NOTE_PROMPT = """To finish after inspecting a chart from a successful step, reply with a single JSON object with keys:
steps (JSON array of integers, e.g. [1, 2, 5], chosen strictly from Eligible step numbers; do not cite failed steps or skill/search/read/edit steps; include the plot step),
evidence (copy ONE exact numeric console line from a cited step),
observation (describe your actual result with n and measured values),
visual (a specific visible feature),
limitation (uncertainty or alternative),
update (what changed relative to prior notes or initial expectation),
next (one unresolved question for future work).
All fields except steps are nonempty strings. If inconclusive say so.
When a shared memory store is active, you may also include an optional "memory_drafts" JSON array of draft objects to commit at finish."""


def recall(previous: Path | None, digest: str) -> list[dict[str, Any]]:
    """Read up to 3 prior exploratory episode notes after verifying artifact hashes."""
    if previous is None:
        return []
    source = previous / "memory.json"
    item = json.loads(source.read_text())
    if item["input_sha256"] != digest or item["status"] != "exploratory":
        raise ValueError("Cannot mix datasets or unfinished episodes")
    for key, expected in item["artifacts"].items():
        if not re.fullmatch(r"step-\d+/(script.sh|analysis.py|plot.png|console.txt)", key):
            raise ValueError("Invalid artifact name")
        if sha256_file(previous / key) != expected:
            raise ValueError("Prior evidence changed")
    if "evidence" not in item["note"]:
        raise ValueError("No linked console evidence")
    return item["prior"][-2:] + [
        dict(episode=previous.name, sha256=sha256_file(source), note=item["note"])
    ]


def validate_note(raw: str, successful: dict[int, Path]) -> dict[str, Any]:
    note = json.loads(raw)
    fields = ("evidence", "observation", "visual", "limitation", "update", "next")
    if not isinstance(note, dict) or not all(
        isinstance(note.get(k), str) and note[k].strip() for k in fields
    ):
        raise ValueError("Include every requested note field as text.")
    refs = note.get("steps")
    if not isinstance(refs, list) or not refs:
        raise ValueError("Field 'steps' must be a nonempty JSON array of integer step numbers, e.g. [1, 2].")
    refs = note["steps"] = [int(i) if str(i).isdecimal() else i for i in refs]
    if not all(type(i) is int and i in successful for i in refs):
        raise ValueError(f"Cite only Eligible step numbers {sorted(successful)} in 'steps'.")
    if not any((successful[i] / "plot.png").exists() for i in refs):
        raise ValueError("Generate and inspect a chart and cite its step before finishing.")
    quote = note["evidence"].strip()
    if not re.search(r"\d", quote) or not any(
        quote == line.strip()
        for i in refs
        for line in (successful[i] / "console.txt").read_text(errors="replace").splitlines()
    ):
        raise ValueError("Copy one exact numeric console line from a cited step as evidence.")
    return {k: note[k] for k in (*fields, "steps")}


def save(out: Path, digest: str, prior: list[dict[str, Any]], note: dict[str, Any]) -> None:
    """Persist a validated note and fingerprints of the cited step files."""
    artifacts = {
        str(p.relative_to(out)): sha256_file(p)
        for i in note["steps"]
        for p in (out / f"step-{i}").iterdir()
    }
    save_json(
        out / "memory.json",
        dict(
            status="exploratory",
            input_sha256=digest,
            prior=prior,
            note=note,
            artifacts=artifacts,
        ),
    )
