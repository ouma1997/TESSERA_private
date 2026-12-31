"""Interactive MemoryPlugin for querying shared memory and staging verified drafts mid-episode."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from plugins import PluginResult, RunContext
from plugins.memory.store import VALID_ACTIONS, VALID_KINDS, MemoryStore

DRAFTS_FILENAME = "memory_drafts.jsonl"
MAX_QUERY_CHARS = 4000


class MemoryPlugin:
    name = "memory"
    prompt_hint = (
        "Query shared memory or stage draft memory updates mid-episode (verified and committed "
        "by the host at episode end). Use a ```memory fenced JSON block:\n"
        '  - Query: {"op": "query", "id": "mem_0001"} or {"op": "query", "modality": "clinical", "kind": "lesson", "keyword": "bmi"}\n'
        '  - Propose 1 or more drafts: {"op": "propose", "drafts": [{"action": "add|revise|confirm|resolve", '
        '"kind": "lesson|claim|question|concept", "topic_key": "short_key", "title": "...", "summary": "...", '
        '"details": {...}, "support_n": 120, "qc_quality": "high|medium|low", "steps": [2], '
        '"evidence_quote": "EXACT numeric console line from step 2", "work_files": ["clean.py"]}]} '
        "(or pass a single draft directly at top level)."
    )

    def __init__(self, store_path: Path, *, author_agent: str = "general_agent", modality: str = "general") -> None:
        self.store_path = store_path.expanduser().resolve()
        self.author_agent = author_agent
        self.modality = modality

    def _run_query(self, req: dict[str, Any]) -> PluginResult:
        store = MemoryStore(self.store_path)
        items = store.query(
            entry_id=req.get("id"),
            kind=req.get("kind"),
            modality=req.get("modality"),
            keyword=req.get("keyword"),
            include_inactive=bool(req.get("include_inactive", False)),
            limit=int(req.get("limit", 8)),
        )
        if not items:
            return PluginResult("No matching memories found.", ok=True, meta={"op": "query", "matches": 0})
        text = json.dumps(items, ensure_ascii=False, indent=2)
        if len(text) > MAX_QUERY_CHARS:
            text = text[:MAX_QUERY_CHARS] + "\n[... truncated; query a specific id for full details ...]"
        return PluginResult(text, ok=True, meta={"op": "query", "matches": len(items)})

    def _stage_one(self, req: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
        action = str(req.get("action") or "add").strip().lower()
        if action not in VALID_ACTIONS:
            raise ValueError(f"action must be one of {VALID_ACTIONS}.")

        kind = str(req.get("kind") or "").strip().lower()
        if action == "add" and kind not in VALID_KINDS:
            raise ValueError(f"kind must be one of {VALID_KINDS}.")
        if action in ("revise", "confirm", "resolve") and not str(req.get("target_id") or "").strip():
            if not (action == "revise" and kind in VALID_KINDS and str(req.get("topic_key") or "").strip()):
                raise ValueError(f"action='{action}' requires 'target_id' (e.g. 'mem_0001').")

        if action in ("add", "revise"):
            if not str(req.get("title") or "").strip() or not str(req.get("summary") or "").strip():
                raise ValueError("Propose requires nonempty 'title' and 'summary'.")

        raw_steps = req.get("steps", [])
        if not isinstance(raw_steps, list):
            raise ValueError("Field 'steps' must be a JSON array of integer step numbers.")
        steps = [int(s) if str(s).isdecimal() else s for s in raw_steps]
        if not all(type(s) is int and (ctx.out_dir / f"step-{s}" / "console.txt").is_file() for s in steps):
            raise ValueError("All 'steps' must refer to completed bash execution steps in this episode.")

        quote = str(req.get("evidence_quote") or req.get("evidence") or "").strip()
        require_quote = not (action == "add" and kind == "question")
        if require_quote:
            if not steps:
                raise ValueError("Include at least one completed bash step in 'steps'.")
            if not quote or not re.search(r"\d", quote):
                raise ValueError("Provide an exact numeric 'evidence_quote' copied from console output.")
            matched = any(
                quote == line.strip()
                for s in steps
                for line in (ctx.out_dir / f"step-{s}" / "console.txt").read_text(errors="replace").splitlines()
            )
            if not matched:
                raise ValueError("evidence_quote did not match any line in cited step console.txt.")

        return {
            "staged_at_step": ctx.step,
            "action": action,
            "kind": kind,
            "target_id": req.get("target_id"),
            "modality": str(req.get("modality") or self.modality),
            "topic_key": req.get("topic_key") or "",
            "title": req.get("title") or "",
            "summary": req.get("summary") or "",
            "details": req.get("details") if isinstance(req.get("details"), dict) else {},
            "support_n": int(req.get("support_n") or 0),
            "qc_quality": str(req.get("qc_quality") or "medium").lower(),
            "steps": steps,
            "evidence_quote": quote,
            "work_files": list(req.get("work_files", []) or []),
            "related_ids": list(req.get("related_ids", []) or []),
        }

    def _run_propose(self, req: dict[str, Any], ctx: RunContext) -> PluginResult:
        items = req.get("drafts")
        if items is not None:
            if not isinstance(items, list) or not items or not all(isinstance(x, dict) for x in items):
                raise ValueError("Field 'drafts' must be a nonempty list of draft objects.")
            staged = [self._stage_one(item, ctx) for item in items]
        else:
            staged = [self._stage_one(req, ctx)]

        drafts_file = ctx.out_dir / DRAFTS_FILENAME
        with drafts_file.open("a", encoding="utf-8") as fh:
            for d in staged:
                fh.write(json.dumps(d, ensure_ascii=False) + "\n")
        labels = ", ".join(f"{d['action']} {d['kind'] or d.get('target_id')} ({d['topic_key'] or '-'})" for d in staged)
        return PluginResult(
            f"Staged {len(staged)} memory draft(s): {labels}. Host will verify and commit at episode end.",
            ok=True,
            meta={"op": "propose", "staged_count": len(staged)},
        )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        try:
            req = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON for memory plugin: {exc.msg}") from exc
        if not isinstance(req, dict):
            raise ValueError('Pass a JSON object with key "op" ("query" or "propose").')
        op = str(req.get("op") or "").strip().lower()
        if op == "query":
            return self._run_query(req)
        if op == "propose":
            return self._run_propose(req, ctx)
        raise ValueError('Key "op" must be "query" or "propose".')


def load_staged_drafts(out_dir: Path) -> list[dict[str, Any]]:
    path = out_dir / DRAFTS_FILENAME
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
