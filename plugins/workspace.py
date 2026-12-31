"""Private working files for one episode, plus scoped /work read and edit plugins."""

from __future__ import annotations

import difflib
import json
import shutil
from pathlib import Path

from plugins import PluginResult, RunContext

MAX_READ_CHARS = 4000
MAX_READ_LINES = 200
MAX_DIFF_LINES = 30


def prepare(out: Path, previous: Path | None) -> None:
    """Fork only after memory.recall has validated the previous episode."""
    work = out / "work"
    if previous is not None and (previous / "work").is_dir():
        source = previous / "work"
        if source.is_symlink():
            raise ValueError("Invalid workspace root")
        shutil.copytree(source, work, symlinks=True)
    else:
        work.mkdir(mode=0o700)


def _resolve_work_path(raw: str, work_root: Path) -> tuple[Path, Path, str]:
    """Resolve a relative or /work/... path strictly inside work_root."""
    text = raw.strip()
    if not text or text in (".", "/work", "/work/"):
        rel = "."
    elif text.startswith("/work/"):
        rel = text[len("/work/") :]
    elif text.startswith("/"):
        raise ValueError("Path must stay inside /work.")
    else:
        rel = text

    root = work_root.resolve()
    candidate = work_root / rel
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("Path must stay inside /work.")
    display = "." if resolved == root else resolved.relative_to(root).as_posix()
    return candidate, resolved, display


def _parse_read_request(body: str) -> tuple[str, int, int]:
    text = body.strip()
    if not text:
        raise ValueError('Pass JSON {"path": "file.py", "offset": 1, "limit": 120}.')
    if text.startswith("{"):
        try:
            req = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON for read: {exc.msg}") from exc
        if not isinstance(req, dict) or not isinstance(req.get("path"), str):
            raise ValueError('Pass JSON with string key "path".')
        path = req["path"]
        offset = req.get("offset", 1)
        limit = req.get("limit", 120)
    else:
        parts = text.split()
        if len(parts) > 3:
            raise ValueError('Pass JSON {"path": "file.py", "offset": 1, "limit": 120}.')
        path = parts[0]
        try:
            offset = int(parts[1]) if len(parts) >= 2 else 1
            limit = int(parts[2]) if len(parts) == 3 else 120
        except ValueError as exc:
            raise ValueError("offset and limit must be integers.") from exc

    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 1:
        raise ValueError("offset must be an integer >= 1.")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be an integer >= 1.")
    return path, offset, min(limit, MAX_READ_LINES)


class ReadPlugin:
    name = "read"
    prompt_hint = (
        "Read a text file (or list a directory) in /work with line numbers; prefer this over "
        "cat/sed in bash for /work scripts and /work/.logs/. "
        'Pass JSON {"path": "file.py", "offset": 1, "limit": 120} (offset/limit optional).'
    )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        raw_path, offset, limit = _parse_read_request(body)
        _, target, rel = _resolve_work_path(raw_path, ctx.out_dir / "work")
        if not target.exists():
            raise ValueError(f"Not found in /work: {rel}")

        if target.is_dir():
            entries = sorted(
                (p.name + ("/" if p.is_dir() else "") for p in target.iterdir())
            )
            shown = entries[:100]
            listing = "\n".join(shown) if shown else "(empty)"
            extra = f"\n[... {len(entries) - len(shown)} more entries ...]" if len(entries) > 100 else ""
            header = f"Directory /work/{rel} ({len(entries)} entries):"
            return PluginResult(
                observation=f"{header}\n{listing}{extra}",
                ok=True,
                meta={"path": rel, "entries": len(entries)},
            )

        with target.open("rb") as f:
            sample = f.read(4096)
        if b"\x00" in sample:
            raise ValueError(f"Binary file cannot be read as text: /work/{rel}")

        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        total = len(lines)
        if total == 0:
            return PluginResult(
                observation=f"File /work/{rel} is empty (0 lines).",
                ok=True,
                meta={"path": rel, "lines": [0, 0], "total_lines": 0},
            )
        if offset > total:
            return PluginResult(
                observation=f"File /work/{rel} has only {total} lines (requested offset {offset}).",
                ok=True,
                meta={"path": rel, "lines": [offset, total], "total_lines": total},
            )

        end = min(total, offset - 1 + limit)
        out_lines: list[str] = []
        used = 0
        shown_end = offset - 1
        truncated_chars = False
        for idx in range(offset - 1, end):
            formatted = f"{idx + 1:4d} | {lines[idx]}"
            if out_lines and used + len(formatted) + 1 > MAX_READ_CHARS:
                truncated_chars = True
                break
            out_lines.append(formatted)
            used += len(formatted) + 1
            shown_end = idx + 1

        header = f"File /work/{rel} (lines {offset}-{shown_end} of {total}):"
        footer = ""
        if shown_end < total:
            reason = "char limit reached; " if truncated_chars else ""
            footer = f"\n[... {reason}next offset={shown_end + 1} ...]"
        return PluginResult(
            observation=header + "\n" + "\n".join(out_lines) + footer,
            ok=True,
            meta={"path": rel, "lines": [offset, shown_end], "total_lines": total},
        )


class EditPlugin:
    name = "edit"
    prompt_hint = (
        "Patch an existing text file in /work for targeted fixes (prefer this over rewriting "
        'whole scripts in bash; create long new scripts with bash heredocs). Pass JSON '
        '{"path": "file.py", "old": "exact text", "new": "replacement"}. '
        'Use old="" only for a short new file; otherwise old must match exactly once.'
    )

    def run(self, body: str, ctx: RunContext) -> PluginResult:
        try:
            req = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON for edit: {exc.msg}") from exc
        if not isinstance(req, dict):
            raise ValueError('Pass a JSON object with keys "path", "old", "new".')

        raw_path = req.get("path")
        old = req.get("old")
        new = req.get("new")
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ValueError('Key "path" must be a nonempty string.')
        if not isinstance(old, str) or not isinstance(new, str):
            raise ValueError('Keys "old" and "new" must be strings.')

        work_root = ctx.out_dir / "work"
        candidate, target, rel = _resolve_work_path(raw_path, work_root)
        if rel == "." or target.is_dir():
            raise ValueError("Cannot edit a directory.")
        if candidate.is_symlink():
            raise ValueError("Refusing to edit a symlink.")

        if not target.exists():
            if old != "":
                raise ValueError(f'File not found: /work/{rel}. Use old="" to create a new file.')
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_text(new, encoding="utf-8")
            n_lines = len(new.splitlines())
            return PluginResult(
                observation=f"Created /work/{rel} ({n_lines} lines).",
                ok=True,
                meta={"path": rel, "created": True, "lines": n_lines},
            )

        if old == "":
            raise ValueError(f'File already exists: /work/{rel}. Provide a nonempty "old" string.')

        before = target.read_text(encoding="utf-8", errors="replace")
        count = before.count(old)
        if count == 0:
            raise ValueError(
                f'Target "old" not found in /work/{rel}. Use `read` to inspect exact lines.'
            )
        if count > 1:
            raise ValueError(
                f'Target "old" matched {count} times in /work/{rel}; include more context.'
            )

        after = before.replace(old, new, 1)
        target.write_text(after, encoding="utf-8")
        diff_lines = list(
            difflib.unified_diff(
                before.splitlines(),
                after.splitlines(),
                fromfile=f"a/{rel}",
                tofile=f"b/{rel}",
                lineterm="",
                n=2,
            )
        )
        preview = "\n".join(diff_lines[:MAX_DIFF_LINES])
        if len(diff_lines) > MAX_DIFF_LINES:
            preview += f"\n[... {len(diff_lines) - MAX_DIFF_LINES} more diff lines ...]"
        return PluginResult(
            observation=(
                f"Edited /work/{rel} ({len(before.splitlines())} -> {len(after.splitlines())} lines).\n"
                + preview
            ),
            ok=True,
            meta={"path": rel, "created": False, "lines": len(after.splitlines())},
        )
