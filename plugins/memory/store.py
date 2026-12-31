"""Shared, evidence-weighted cohort memory store with code/plot provenance links."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.artifacts import save_json, sha256_file

VALID_KINDS = ("lesson", "claim", "question", "concept")
VALID_ACTIONS = ("add", "revise", "confirm", "resolve")
QC_RANK = {"low": 0, "medium": 1, "high": 2}
PRUNE_TRUST = 0.25


def _norm_topic(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def _rel_path(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _verify_evidence_and_artifacts(
    draft: dict[str, Any],
    out_dir: Path,
    successful: dict[int, Path],
    base_root: Path,
    input_sha256: str,
) -> tuple[dict[str, Any], bool]:
    """Verify console grounding and collect SHA-256 hashes of cited scripts, logs, and plots."""
    action = str(draft.get("action", "add"))
    kind = str(draft.get("kind", ""))
    raw_steps = draft.get("steps", [])
    if not isinstance(raw_steps, list):
        raise ValueError("Draft field 'steps' must be a list of integer step numbers.")
    steps = [int(s) if str(s).isdecimal() else s for s in raw_steps]
    if not all(type(s) is int and s in successful for s in steps):
        raise ValueError(f"Draft cites invalid steps; eligible steps: {sorted(successful)}.")

    quote = str(draft.get("evidence_quote") or draft.get("evidence") or "").strip()
    require_quote = not (action == "add" and kind == "question")
    if require_quote:
        if not steps:
            raise ValueError("Draft must cite at least one successful execution step.")
        if not quote or not re.search(r"\d", quote):
            raise ValueError("Draft 'evidence_quote' must contain at least one measured number.")
        matched = any(
            quote == line.strip()
            for s in steps
            for line in (successful[s] / "console.txt").read_text(errors="replace").splitlines()
        )
        if not matched:
            raise ValueError("Draft 'evidence_quote' must match one exact line from a cited console.txt.")

    script_paths: list[str] = []
    console_paths: list[str] = []
    plot_paths: list[str] = []
    hashes: dict[str, str] = {}
    for s in steps:
        sdir = successful[s]
        for fname, bucket in (
            ("script.sh", script_paths),
            ("console.txt", console_paths),
            ("plot.png", plot_paths),
        ):
            fpath = sdir / fname
            if fpath.is_file():
                rel = _rel_path(fpath, base_root)
                bucket.append(rel)
                hashes[rel] = sha256_file(fpath)

    # Link optional /work files (analysis scripts or cleaned tables) strictly inside out_dir/work
    work_root = (out_dir / "work").resolve()
    work_files: list[str] = []
    for raw_wf in draft.get("work_files", []) or []:
        if not isinstance(raw_wf, str) or not raw_wf.strip():
            continue
        cleaned = raw_wf.strip()
        if cleaned.startswith("/work/"):
            cleaned = cleaned[len("/work/") :]
        elif cleaned.startswith("/"):
            continue
        cand = (work_root / cleaned).resolve()
        if cand.is_file() and cand.is_relative_to(work_root):
            rel = _rel_path(cand, base_root)
            work_files.append(rel)
            hashes[rel] = sha256_file(cand)

    artifacts = {
        "episode": out_dir.name,
        "steps": steps,
        "evidence_quote": quote,
        "input_sha256": input_sha256,
        "script_paths": sorted(set(script_paths)),
        "console_paths": sorted(set(console_paths)),
        "plot_paths": sorted(set(plot_paths)),
        "work_files": sorted(set(work_files)),
        "artifact_sha256": hashes,
    }
    return artifacts, bool(plot_paths)


@dataclass
class CommitReport:
    accepted: list[str]
    superseded: list[tuple[str, str]]
    quarantined: list[str]
    resolved: list[str]
    confirmed: list[str]
    rejected: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "superseded": [list(pair) for pair in self.superseded],
            "quarantined": self.quarantined,
            "resolved": self.resolved,
            "confirmed": self.confirmed,
            "rejected": self.rejected,
        }


class MemoryStore:
    """Persistent, cross-modality memory store backed by plain JSON + JSONL history."""

    def __init__(self, path: Path) -> None:
        self.path = path.expanduser().resolve()
        self.history_path = self.path.with_name(self.path.stem + "_history.jsonl")
        self.base_root = self.path.parent
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        if self.path.is_file():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return {"version": 1, "next_id": 1, "entries": []}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        save_json(self.path, self.data)

    def _log(self, event: dict[str, Any]) -> None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        with self.history_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")

    def _alloc_id(self) -> str:
        num = int(self.data["next_id"])
        self.data["next_id"] = num + 1
        return f"mem_{num:04d}"

    @property
    def entries(self) -> list[dict[str, Any]]:
        return self.data["entries"]

    def get(self, entry_id: str) -> dict[str, Any] | None:
        for item in self.entries:
            if item["id"] == entry_id:
                return item
        return None

    def query(
        self,
        *,
        entry_id: str | None = None,
        kind: str | None = None,
        modality: str | None = None,
        keyword: str | None = None,
        include_inactive: bool = False,
        limit: int = 12,
    ) -> list[dict[str, Any]]:
        if entry_id:
            found = self.get(entry_id)
            return [found] if found else []
        kw = (keyword or "").strip().lower()
        out: list[dict[str, Any]] = []
        for item in self.entries:
            if not include_inactive and item["status"] not in ("active", "open"):
                continue
            if kind and item["kind"] != kind:
                continue
            if modality and item["modality"] != modality:
                continue
            if kw:
                blob = json.dumps(
                    [item["id"], item["title"], item["summary"], item["topic_key"], item["details"]],
                    ensure_ascii=False,
                ).lower()
                if kw not in blob:
                    continue
            out.append(item)
        out.sort(key=lambda x: (x["trust"], x["support_n"], x["id"]), reverse=True)
        return out[:limit]

    def _find_incumbent(self, draft: dict[str, Any], kind: str, topic_key: str) -> dict[str, Any] | None:
        target_id = draft.get("target_id")
        if isinstance(target_id, str) and target_id.strip():
            return self.get(target_id.strip())
        if not topic_key:
            return None
        for item in reversed(self.entries):
            if item["status"] in ("active", "open") and item["kind"] == kind and item["topic_key"] == topic_key:
                return item
        return None

    def _should_quarantine(
        self,
        incumbent: dict[str, Any] | None,
        new_qc: str,
        new_n: int,
        new_details: dict[str, Any],
    ) -> str | None:
        if new_qc == "low" and incumbent is None and new_n < 20:
            return "low_quality_small_sample"
        if incumbent is None:
            return None
        old_rank = QC_RANK.get(incumbent.get("qc_quality", "medium"), 1)
        new_rank = QC_RANK.get(new_qc, 1)
        old_n = int(incumbent.get("support_n", 0) or 0)
        old_dir = str(incumbent.get("details", {}).get("direction", "")).lower()
        new_dir = str(new_details.get("direction", "")).lower()
        contradicts = bool(old_dir and new_dir and old_dir != new_dir)

        if new_rank < old_rank:
            return f"lower_qc({new_qc}<{incumbent.get('qc_quality')})"
        if contradicts and old_n >= 30 and 0 < new_n < 0.5 * old_n:
            return f"underpowered_contradiction(n={new_n}<0.5*{old_n})"
        return None

    def penalize(self, entry_id: str, reason: str, episode: str = "") -> dict[str, Any]:
        """Asymmetrically decay trust on reuse failure; archive if below PRUNE_TRUST."""
        item = self.get(entry_id)
        if item is None:
            raise ValueError(f"Unknown memory id: {entry_id}")
        item["trust"] = round(max(0.05, 0.75 * float(item["trust"])), 4)
        if episode:
            item["updated_episode"] = episode
        if item["trust"] < PRUNE_TRUST and item["status"] == "active":
            item["status"] = "archived"
        self._log({"op": "penalize", "id": entry_id, "trust": item["trust"], "status": item["status"], "reason": reason})
        self._save()
        return item

    def commit_drafts(
        self,
        drafts: list[dict[str, Any]],
        *,
        out_dir: Path,
        successful: dict[int, Path],
        input_sha256: str,
        author_agent: str,
        modality: str,
    ) -> CommitReport:
        """Verify and commit staged drafts using evidence-weighted conflict resolution."""
        report = CommitReport([], [], [], [], [], [])
        for idx, draft in enumerate(drafts):
            action = str(draft.get("action", "add")).strip().lower()
            if action not in VALID_ACTIONS:
                report.rejected.append({"draft_index": str(idx), "reason": f"Invalid action: {action}"})
                continue
            try:
                artifacts, has_plot = _verify_evidence_and_artifacts(
                    draft, out_dir, successful, self.base_root, input_sha256
                )
            except ValueError as exc:
                report.rejected.append({"draft_index": str(idx), "reason": str(exc)})
                self._log({"op": "reject", "episode": out_dir.name, "reason": str(exc), "draft": draft})
                continue

            if action == "resolve":
                tid = str(draft.get("target_id") or "").strip()
                target = self.get(tid)
                if target is None:
                    report.rejected.append({"draft_index": str(idx), "reason": f"Unknown target_id: {tid}"})
                    continue
                target["status"] = "resolved"
                target["updated_episode"] = out_dir.name
                target.setdefault("resolution", {})
                target["resolution"] = {
                    "summary": str(draft.get("summary") or draft.get("title") or "").strip(),
                    "episode": out_dir.name,
                    "artifacts": artifacts,
                }
                report.resolved.append(tid)
                self._log({"op": "resolve", "id": tid, "episode": out_dir.name})
                continue

            if action == "confirm":
                tid = str(draft.get("target_id") or "").strip()
                target = self.get(tid)
                if target is None:
                    report.rejected.append({"draft_index": str(idx), "reason": f"Unknown target_id: {tid}"})
                    continue
                old_t = float(target["trust"])
                target["trust"] = round(min(1.0, old_t + 0.08 * (1.0 - old_t)), 4)
                new_n = int(draft.get("support_n", 0) or 0)
                target["support_n"] = max(int(target.get("support_n", 0) or 0), new_n)
                target["updated_episode"] = out_dir.name
                target.setdefault("confirmations", []).append(artifacts)
                report.confirmed.append(tid)
                self._log({"op": "confirm", "id": tid, "trust": target["trust"], "episode": out_dir.name})
                continue

            # add or revise
            kind = str(draft.get("kind") or "").strip().lower()
            if action == "revise" and not kind and draft.get("target_id"):
                prev_target = self.get(str(draft["target_id"]).strip())
                if prev_target is not None:
                    kind = prev_target["kind"]
            if kind not in VALID_KINDS:
                report.rejected.append({"draft_index": str(idx), "reason": f"Invalid kind: {kind}"})
                continue

            title = str(draft.get("title") or "").strip()
            summary = str(draft.get("summary") or "").strip()
            if not title or not summary:
                report.rejected.append({"draft_index": str(idx), "reason": "title and summary must be nonempty."})
                continue

            details = draft.get("details") if isinstance(draft.get("details"), dict) else {}
            topic_key = _norm_topic(str(draft.get("topic_key") or title))
            qc_quality = str(draft.get("qc_quality") or details.get("qc_quality") or "medium").lower()
            if qc_quality not in QC_RANK:
                qc_quality = "medium"
            support_n = int(draft.get("support_n") or details.get("n") or 0)

            incumbent = self._find_incumbent(draft, kind, topic_key)
            q_reason = self._should_quarantine(incumbent, qc_quality, support_n, details)
            new_id = self._alloc_id()

            if q_reason is not None:
                entry = {
                    "id": new_id,
                    "kind": kind,
                    "author_agent": author_agent,
                    "modality": str(draft.get("modality") or modality),
                    "title": title,
                    "summary": summary,
                    "details": details,
                    "topic_key": topic_key,
                    "status": "quarantined",
                    "quarantine_reason": q_reason,
                    "trust": 0.15,
                    "support_n": support_n,
                    "qc_quality": qc_quality,
                    "has_plot": has_plot,
                    "created_episode": out_dir.name,
                    "updated_episode": out_dir.name,
                    "supersedes": None,
                    "superseded_by": None,
                    "related_ids": [incumbent["id"]] if incumbent else list(draft.get("related_ids", []) or []),
                    "artifacts": artifacts,
                }
                self.entries.append(entry)
                report.quarantined.append(new_id)
                self._log({"op": "quarantine", "id": new_id, "reason": q_reason, "episode": out_dir.name})
                continue

            base_trust = 0.65 if has_plot else 0.55
            if qc_quality == "high":
                base_trust += 0.10
            if kind == "question":
                status = "open"
            else:
                status = "active"

            supersedes: str | None = None
            if incumbent is not None and kind != "question":
                incumbent["status"] = "superseded"
                incumbent["superseded_by"] = new_id
                incumbent["updated_episode"] = out_dir.name
                supersedes = incumbent["id"]
                base_trust = min(1.0, max(float(incumbent["trust"]), base_trust) + 0.08 * (1.0 - float(incumbent["trust"])))
                report.superseded.append((incumbent["id"], new_id))

            entry = {
                "id": new_id,
                "kind": kind,
                "author_agent": author_agent,
                "modality": str(draft.get("modality") or modality),
                "title": title,
                "summary": summary,
                "details": details,
                "topic_key": topic_key,
                "status": status,
                "trust": round(min(1.0, base_trust), 4),
                "support_n": support_n,
                "qc_quality": qc_quality,
                "has_plot": has_plot,
                "created_episode": out_dir.name,
                "updated_episode": out_dir.name,
                "supersedes": supersedes,
                "superseded_by": None,
                "related_ids": list(draft.get("related_ids", []) or []),
                "artifacts": artifacts,
            }
            self.entries.append(entry)
            report.accepted.append(new_id)
            self._log({"op": action, "id": new_id, "supersedes": supersedes, "episode": out_dir.name})

        self._save()
        return report

    def render_catalog(self, modality: str | None = None, max_items: int = 24) -> str:
        """Compact prompt catalog: current modality active items + high-trust cross-modal items."""
        own: list[dict[str, Any]] = []
        cross: list[dict[str, Any]] = []
        for item in self.entries:
            if item["status"] not in ("active", "open"):
                continue
            if item["kind"] != "question" and float(item["trust"]) < PRUNE_TRUST:
                continue
            if modality and item["modality"] == modality:
                own.append(item)
            elif item["kind"] == "question" or float(item["trust"]) >= 0.45:
                cross.append(item)

        own.sort(key=lambda x: (x["trust"], x["support_n"], x["id"]), reverse=True)
        cross.sort(key=lambda x: (x["trust"], x["support_n"], x["id"]), reverse=True)
        if not own and not cross:
            return "(empty shared memory store)"

        def _fmt(item: dict[str, Any]) -> str:
            arts = item.get("artifacts", {})
            n_scripts = len(arts.get("script_paths", [])) + len(arts.get("work_files", []))
            n_plots = len(arts.get("plot_paths", []))
            return (
                f"- [{item['id']} | {item['kind']} | {item['modality']} | {item['status']} | "
                f"n={item['support_n']} | trust={item['trust']:.2f} | topic={item['topic_key']}] "
                f"{item['title']}: {item['summary']} (scripts={n_scripts}, plots={n_plots})"
            )

        lines: list[str] = []
        if own:
            lines.append(f"Active memories ({modality}):")
            lines.extend(_fmt(x) for x in own[: max_items // 2])
        if cross:
            label = "Cross-modality active memories & open questions:" if modality else "Active shared memories:"
            lines.append(label)
            lines.extend(_fmt(x) for x in cross[: max_items - len(own[: max_items // 2])])
        lines.append('Use the `memory` tool (`{"op": "query", "id": "mem_0001"}`) for full details and linked scripts/plots.')
        return "\n".join(lines)

    def stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for item in self.entries:
            counts[item["status"]] = counts.get(item["status"], 0) + 1
        active = counts.get("active", 0) + counts.get("open", 0)
        # Check if multiple active claims share a topic_key with conflicting directions
        seen_dirs: dict[str, set[str]] = {}
        for item in self.entries:
            if item["status"] == "active" and item["kind"] == "claim":
                d = str(item.get("details", {}).get("direction", "")).lower()
                if d and item["topic_key"]:
                    seen_dirs.setdefault(item["topic_key"], set()).add(d)
        contradictions = sum(1 for dirs in seen_dirs.values() if len(dirs) > 1)
        rate = contradictions / max(1, len(seen_dirs)) if seen_dirs else 0.0
        return {
            "active_memories": active,
            "superseded_memories": counts.get("superseded", 0),
            "quarantined_memories": counts.get("quarantined", 0),
            "resolved_questions": counts.get("resolved", 0),
            "archived_memories": counts.get("archived", 0),
            "contradiction_rate": round(rate, 4),
        }
