"""Render a self-contained HTML audit page for any TESSERA episode or multi-wave run directory."""

from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path
from typing import Any

from core.artifacts import sha256_file

_CSS = """
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
       max-width: 1120px; margin: 24px auto; padding: 0 20px; color: #1a1f24; background: #fafbfc; line-height: 1.5; }
h1, h2, h3 { color: #0f172a; margin-top: 1.4em; }
.meta { display: flex; flex-wrap: wrap; gap: 10px 18px; background: #fff; border: 1px solid #d8dee4;
        border-radius: 6px; padding: 12px 16px; font-size: 13px; }
.card { background: #fff; border: 1px solid #d8dee4; border-radius: 6px; padding: 14px 16px; margin: 14px 0; }
.card.rejected { border-left: 4px solid #cf222e; }
.card.ok { border-left: 4px solid #1a7f37; }
.card.fail { border-left: 4px solid #bf8700; }
.card.finish { border-left: 4px solid #0969da; }
.head { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 8px; }
.pill { display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 12px; font-weight: 600;
        background: #eaeef2; color: #24292f; }
.pill.ok { background: #dafbe1; color: #116329; }
.pill.fail { background: #fff8c5; color: #7d4e00; }
.pill.rejected { background: #ffebe9; color: #a40e26; }
.pill.finish { background: #ddf4ff; color: #0550ae; }
pre { background: #f6f8fa; border: 1px solid #e1e4e8; border-radius: 5px; padding: 10px 12px;
      overflow-x: auto; font-size: 12.5px; white-space: pre-wrap; word-break: break-word; }
details { margin: 8px 0; }
summary { cursor: pointer; font-weight: 600; font-size: 13px; color: #24292f; }
img.plot { max-width: 100%; border: 1px solid #d0d7de; border-radius: 4px; margin-top: 8px; background: #fff; }
table { border-collapse: collapse; width: 100%; font-size: 13px; background: #fff; }
th, td { border: 1px solid #d8dee4; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #f6f8fa; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12.5px; }
"""


def _esc(val: Any) -> str:
    return html.escape(str(val))


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _embed_png(path: Path) -> str:
    if not path.is_file():
        return ""
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f'<img class="plot" src="data:image/png;base64,{b64}" alt="{_esc(path.name)}">'


def render_episode(ep_dir: Path, out_html: Path | None = None) -> Path:
    """Render one episode directory (containing events.jsonl) into a self-contained trace.html."""
    ep_dir = ep_dir.expanduser().resolve()
    events_path = ep_dir / "events.jsonl"
    if not events_path.is_file():
        raise FileNotFoundError(f"No events.jsonl found in {ep_dir}")

    req = _read_json(ep_dir / "request.json") or {}
    mem = _read_json(ep_dir / "memory.json")
    commit = _read_json(ep_dir / "memory_commit.json")
    events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    total_out = sum(int(e.get("usage", {}).get("completion_tokens", 0) or 0) for e in events)
    peak_tok = max((int(e.get("usage", {}).get("total_tokens", 0) or 0) for e in events), default=0)
    n_rej = sum(1 for e in events if e.get("rejected"))

    parts: list[str] = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        f"<title>TESSERA Audit — {_esc(ep_dir.name)}</title>",
        f"<style>{_CSS}</style></head><body>",
        f"<h1>Episode Audit: <code>{_esc(ep_dir.name)}</code></h1>",
        "<div class='meta'>",
        f"<span><b>Model:</b> <code>{_esc(req.get('model', '?'))}</code></span>",
        f"<span><b>Thinking:</b> <code>{_esc(req.get('enable_thinking', False))}</code></span>",
        f"<span><b>Modality / Agent:</b> <code>{_esc(req.get('modality') or '-')}</code> / <code>{_esc(req.get('author_agent') or '-')}</code></span>",
        f"<span><b>Turns:</b> {len(events)} (rejected: {n_rej})</span>",
        f"<span><b>Output tokens:</b> {total_out} | <b>Peak context:</b> {peak_tok}</span>",
        f"<span><b>Memory note:</b> {'YES' if mem else 'NO'}</span>",
        "</div>",
    ]

    if req:
        parts.append(
            "<details><summary>Request, Plugins & System Prompt</summary>"
            f"<pre>{_esc(json.dumps({k: v for k, v in req.items() if k != 'system'}, ensure_ascii=False, indent=2))}</pre>"
            f"<details><summary>System Prompt</summary><pre>{_esc(req.get('system', ''))}</pre></details>"
            "</details>"
        )

    parts.append("<h2>Step-by-Step Trace</h2>")
    for ev in events:
        step = ev.get("step")
        action = ev.get("action")
        rej = ev.get("rejected")
        ok = ev.get("ok")
        if rej:
            cls, badge = "rejected", "rejected"
        elif action == "finish":
            cls, badge = "finish", "finish"
        elif ok is False:
            cls, badge = "fail", f"fail (exit={ev.get('exit')})"
        else:
            cls, badge = "ok", "ok"

        usage = ev.get("usage") or {}
        tok_info = f"out={usage.get('completion_tokens', 0)} / total={usage.get('total_tokens', 0)}"
        rchr = ev.get("reasoning_chars", 0)
        if rchr:
            tok_info += f" | reasoning={rchr} chars"

        parts.append(f"<div class='card {cls}'>")
        parts.append(
            f"<div class='head'><div><b>Step {_esc(step)}</b> — <code>{_esc(action or 'none')}</code> "
            f"<span class='pill {cls}'>{_esc(badge)}</span></div>"
            f"<div style='font-size:12px;color:#57606a'>{_esc(tok_info)}</div></div>"
        )

        if ev.get("reasoning"):
            parts.append(
                f"<details><summary>Thinking / Reasoning ({len(ev['reasoning'])} chars)</summary>"
                f"<pre>{_esc(ev['reasoning'])}</pre></details>"
            )
        elif rchr:
            parts.append(
                f"<div style='font-size:12px;color:#57606a'><i>Reasoning recorded as length only ({rchr} chars; full text logging enabled for new runs).</i></div>"
            )

        parts.append(f"<details open><summary>Assistant Reply</summary><pre>{_esc(ev.get('reply', ''))}</pre></details>")

        step_dir = ep_dir / f"step-{step}"
        if (step_dir / "script.sh").is_file():
            parts.append(
                f"<details><summary>Executed Script (<code>step-{_esc(step)}/script.sh</code>)</summary>"
                f"<pre>{_esc((step_dir / 'script.sh').read_text(errors='replace'))}</pre></details>"
            )
        if (step_dir / "console.txt").is_file():
            console = (step_dir / "console.txt").read_text(errors="replace")
            trim_note = f" — full log at /work/{ev['log_path']}" if ev.get("log_path") else ""
            parts.append(
                f"<details><summary>Console Output ({len(console)} chars{_esc(trim_note)})</summary>"
                f"<pre>{_esc(console)}</pre></details>"
            )
        elif ev.get("observation"):
            parts.append(
                "<details><summary>Tool Observation</summary>"
                f"<pre>{_esc(ev['observation'])}</pre></details>"
            )
        if (step_dir / "plot.png").is_file():
            parts.append(
                f"<details open><summary>Generated Chart (<code>step-{_esc(step)}/plot.png</code>)</summary>"
                f"{_embed_png(step_dir / 'plot.png')}</details>"
            )
        if rej:
            parts.append(f"<pre style='background:#ffebe9;border-color:#ff8182'><b>Rejected:</b> {_esc(rej)}</pre>")
        parts.append("</div>")

    if mem:
        parts.append("<h2>Final Episode Memory (<code>memory.json</code>)</h2>")
        parts.append(f"<pre>{_esc(json.dumps(mem.get('note', mem), ensure_ascii=False, indent=2))}</pre>")
    if commit:
        parts.append("<h2>Shared Memory Store Commit (<code>memory_commit.json</code>)</h2>")
        parts.append(f"<pre>{_esc(json.dumps(commit, ensure_ascii=False, indent=2))}</pre>")

    work_dir = ep_dir / "work"
    if work_dir.is_dir():
        files = sorted(
            p.relative_to(work_dir).as_posix()
            for p in work_dir.rglob("*")
            if p.is_file() and ".cache/" not in p.as_posix()
        )
        if files:
            parts.append(f"<details><summary>Workspace Files ({len(files)})</summary><pre>{_esc(chr(10).join(files))}</pre></details>")

    parts.append("</body></html>")
    target = out_html or (ep_dir / "trace.html")
    target.write_text("\n".join(parts), encoding="utf-8")
    return target


def render_run_root(run_dir: Path) -> Path:
    """Render either one episode or a multi-wave directory with memory_store.json + trace_index.html."""
    run_dir = run_dir.expanduser().resolve()
    if (run_dir / "events.jsonl").is_file():
        return render_episode(run_dir)

    wave_dirs = sorted(p for p in run_dir.iterdir() if p.is_dir() and (p / "events.jsonl").is_file())
    if not wave_dirs and not (run_dir / "memory_store.json").is_file():
        raise FileNotFoundError(f"No events.jsonl or memory_store.json found in {run_dir}")

    rendered_waves: list[tuple[Path, Path]] = []
    for wd in wave_dirs:
        rendered_waves.append((wd, render_episode(wd)))

    parts: list[str] = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        f"<title>TESSERA Multi-Wave Audit — {_esc(run_dir.name)}</title>",
        f"<style>{_CSS}</style></head><body>",
        f"<h1>Multi-Wave Audit: <code>{_esc(run_dir.name)}</code></h1>",
    ]

    if rendered_waves:
        parts.append("<h2>Episodes / Waves</h2><table><tr><th>Episode</th><th>Events</th><th>Memory Note</th><th>Trace</th></tr>")
        for wd, html_p in rendered_waves:
            n_ev = len((wd / "events.jsonl").read_text(encoding="utf-8").splitlines())
            has_mem = "YES" if (wd / "memory.json").is_file() else "NO"
            rel = html_p.relative_to(run_dir).as_posix()
            parts.append(
                f"<tr><td><code>{_esc(wd.name)}</code></td><td>{n_ev}</td><td>{has_mem}</td>"
                f"<td><a href='{_esc(rel)}'>Open trace.html</a></td></tr>"
            )
        parts.append("</table>")

    store = _read_json(run_dir / "memory_store.json")
    if store:
        entries = store.get("entries", [])
        parts.append(f"<h2>Shared Memory Store ({len(entries)} entries)</h2>")
        parts.append(
            "<table><tr><th>ID</th><th>Kind / Modality</th><th>Status / Trust / n</th>"
            "<th>Title &amp; Summary</th><th>Linked Code &amp; Plots (SHA-256 Check)</th></tr>"
        )
        for e in entries:
            arts = e.get("artifacts", {})
            hashes = arts.get("artifact_sha256", {})
            link_rows: list[str] = []
            for rel in sorted(hashes):
                fpath = run_dir / rel
                if not fpath.is_file():
                    status = "MISSING"
                elif sha256_file(fpath) == hashes[rel]:
                    status = "OK"
                else:
                    status = "CHANGED"
                link_rows.append(f"<div><code>{_esc(rel)}</code> [{status}]</div>")
            ev_q = arts.get("evidence_quote", "")
            parts.append(
                f"<tr><td><code>{_esc(e['id'])}</code></td>"
                f"<td>{_esc(e['kind'])}<br><code>{_esc(e['modality'])}</code><br><small>{_esc(e.get('author_agent', ''))}</small></td>"
                f"<td><b>{_esc(e['status'])}</b><br>τ={_esc(e['trust'])}<br>n={_esc(e['support_n'])}</td>"
                f"<td><b>{_esc(e['title'])}</b><br>{_esc(e['summary'])}"
                f"<br><small><code>{_esc(ev_q)}</code></small></td>"
                f"<td>{''.join(link_rows) or '—'}</td></tr>"
            )
        parts.append("</table>")

    parts.append("</body></html>")
    index_path = run_dir / "trace_index.html"
    index_path.write_text("\n".join(parts), encoding="utf-8")
    return index_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Episode directory or multi-wave run directory.")
    args = parser.parse_args()
    out = render_run_root(args.target)
    print(out)


if __name__ == "__main__":
    main()
