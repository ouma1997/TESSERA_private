"""Minimal stdlib-only stdio MCP server inside desk/ bridging dsh to TESSERA.

Exposes 4 thin tools backed directly by TESSERA's own Python modules:
  - tessera_list_workspace : inspect curated CSVs, catalogs, runs, and memory stores
  - tessera_query_memory   : read/query SHA-256 verified MemoryStore entries
  - tessera_plan_topics    : run plugins.teacher (+ Local Critic) and render trace.html
  - tessera_run_episode    : run run.py (local Qwen4 only, sandbox + SHA-256 MemoryStore) and render trace.html

Completely decoupled: lives solely in desk/; deleting desk/ leaves TESSERA untouched.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("TESSERA_ROOT") or Path(__file__).resolve().parent.parent).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from plugins.memory import MemoryStore  # noqa: E402

PY_BIN = os.environ.get("TESSERA_PYTHON_BIN") or sys.executable
LOCAL_BASE_URL = os.environ.get("TESSERA_LOCAL_URL") or "http://127.0.0.1:8003/v1"
LOCAL_MODEL = os.environ.get("TESSERA_LOCAL_MODEL") or "qwen4-35b-a3b-official-ud-iq4_xs"
DEFAULT_CURATED_DIR = ROOT / "runs" / "20261230_qwen_goal_eval" / "curated"
DEFAULT_OUT_ROOT = ROOT / "runs" / "desk_runs"
RUNS_DIR = (ROOT / "runs").resolve()

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")


def _safe_under_runs(raw: str | None, default: Path) -> Path:
    if not raw:
        return default.resolve()
    p = Path(raw)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    else:
        p = p.resolve()
    if p != RUNS_DIR and RUNS_DIR not in p.parents:
        raise ValueError(f"Path must be inside {RUNS_DIR}: {raw}")
    return p


def _safe_input_path(raw: str) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        cand_cur = (DEFAULT_CURATED_DIR / p.name).resolve()
        if cand_cur.is_file():
            return cand_cur
        p = (ROOT / p).resolve()
    else:
        p = p.resolve()
    archive_dir = (ROOT / "archive").resolve()
    if p == archive_dir or archive_dir in p.parents:
        raise ValueError("Access to archive/ is forbidden.")
    if not p.exists():
        raise ValueError(f"Input path does not exist: {raw}")
    return p


def _run_cmd(cmd: list[str], timeout: int = 1800) -> dict[str, Any]:
    proc = subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return {
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout[-4000:],
        "stderr_tail": proc.stderr[-2000:],
    }


def _render_trace(out_root: Path) -> None:
    subprocess.run(
        [PY_BIN, "-m", "core.trace", str(out_root)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _tool_list_workspace(_args: dict[str, Any]) -> dict[str, Any]:
    curated_files = (
        sorted(p.name for p in DEFAULT_CURATED_DIR.glob("*.csv"))
        if DEFAULT_CURATED_DIR.is_dir()
        else []
    )
    catalogs = sorted(
        str(p.relative_to(ROOT))
        for p in RUNS_DIR.rglob("metadata_catalog.json")
        if p.is_file()
    ) if RUNS_DIR.is_dir() else []
    stores = []
    if RUNS_DIR.is_dir():
        for p in sorted(RUNS_DIR.glob("*/memory_store.json"), reverse=True):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                n_entries = len(data.get("entries", []))
            except Exception:
                n_entries = -1
            stores.append({"path": str(p.relative_to(ROOT)), "entries": n_entries})
    return {
        "local_endpoint": LOCAL_BASE_URL,
        "local_model": LOCAL_MODEL,
        "default_curated_dir": str(DEFAULT_CURATED_DIR.relative_to(ROOT)),
        "curated_csvs": curated_files,
        "catalogs": catalogs,
        "memory_stores": stores,
        "default_out_root": str(DEFAULT_OUT_ROOT.relative_to(ROOT)),
    }


def _tool_query_memory(args: dict[str, Any]) -> dict[str, Any]:
    default_store = ROOT / "runs" / "20261230_post_distill_eval" / "memory_store.json"
    if not default_store.exists():
        default_store = DEFAULT_OUT_ROOT / "memory_store.json"
    store_path = _safe_under_runs(args.get("store_path"), default_store)
    if not store_path.exists():
        return {"store_path": str(store_path.relative_to(ROOT)), "entries": [], "note": "Store does not exist yet."}
    store = MemoryStore(store_path)
    entries = store.query(
        keyword=(str(args.get("query") or "").strip() or None),
        modality=args.get("modality") or None,
        kind=args.get("kind") or None,
        include_inactive=bool(args.get("include_inactive", False)),
        limit=int(args.get("limit") or 20),
    )
    compact = []
    for e in entries:
        art = e.get("artifacts") or {}
        compact.append({
            "id": e.get("id"),
            "kind": e.get("kind"),
            "status": e.get("status"),
            "modality": e.get("modality"),
            "author_agent": e.get("author_agent"),
            "topic_key": e.get("topic_key"),
            "title": e.get("title"),
            "summary": e.get("summary"),
            "trust": e.get("trust"),
            "support_n": e.get("support_n"),
            "qc_quality": e.get("qc_quality"),
            "evidence_quote": art.get("evidence_quote"),
            "sha256_artifact_count": len(art.get("artifact_sha256") or {}),
            "episode": art.get("episode"),
        })
    return {
        "store_path": str(store_path.relative_to(ROOT)),
        "count": len(compact),
        "entries": compact,
    }


def _tool_plan_topics(args: dict[str, Any]) -> dict[str, Any]:
    run_name = str(args.get("run_name") or "teacher_desk")
    if not _SAFE_NAME_RE.match(run_name):
        raise ValueError(f"Invalid run_name: {run_name}")
    out_root = _safe_under_runs(args.get("out_root"), DEFAULT_OUT_ROOT)
    out_dir = out_root / run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    catalog = _safe_under_runs(args.get("catalog_path"), DEFAULT_CURATED_DIR / "metadata_catalog.json")
    if not catalog.is_file():
        raise ValueError(f"Catalog not found: {catalog}")
    mem_store = _safe_under_runs(args.get("memory_store"), out_root / "memory_store.json")

    provider = str(args.get("provider") or "local").lower()
    budget = max(3, min(int(args.get("budget") or 6), 10))
    cmd = [
        PY_BIN, "-m", "plugins.teacher",
        "--catalog", str(catalog),
        "--memory-store", str(mem_store),
        "--out-dir", str(out_dir),
        "--budget", str(budget),
    ]
    if args.get("online", True):
        cmd.append("--online")

    if provider == "openai":
        model = str(args.get("model") or "gpt-6.3-astra")
        max_cost = float(args.get("max_cost_usd") or 1.0)
        cmd.extend(["--openai", "--model", model, "--max-cost-usd", str(max_cost)])
    else:
        model = str(args.get("model") or LOCAL_MODEL)
        if "uncensored" in model.lower() or "heretic" in model.lower():
            raise ValueError(f"Refusing uncensored model: {model}")
        cmd.extend(["--base-url", LOCAL_BASE_URL, "--model", model, "--thinking"])

    res = _run_cmd(cmd, timeout=900)
    _render_trace(out_root)

    agenda_path = out_dir / "research_agenda.json"
    agenda = json.loads(agenda_path.read_text(encoding="utf-8")) if agenda_path.is_file() else None
    return {
        "returncode": res["returncode"],
        "out_dir": str(out_dir.relative_to(ROOT)),
        "agenda_path": str(agenda_path.relative_to(ROOT)) if agenda_path.is_file() else None,
        "trace_path": str((out_dir / "trace.html").relative_to(ROOT)) if (out_dir / "trace.html").is_file() else None,
        "topics": [
            {
                "topic_id": t.get("topic_id"),
                "title": t.get("title"),
                "modality": t.get("modality"),
                "curated_files": t.get("curated_files"),
                "biological_question": t.get("biological_question"),
            }
            for t in (agenda or {}).get("topics", [])
        ],
        "meta": (agenda or {}).get("_meta"),
        "stderr_tail": res["stderr_tail"] if res["returncode"] != 0 else "",
    }


def _tool_run_episode(args: dict[str, Any]) -> dict[str, Any]:
    ep_name = str(args.get("episode_name") or "")
    if not _SAFE_NAME_RE.match(ep_name):
        raise ValueError(f"Invalid episode_name: {ep_name}")
    task = str(args.get("task") or "").strip()
    if not task:
        raise ValueError("task is required")
    raw_inputs = args.get("inputs") or []
    if not isinstance(raw_inputs, list) or not raw_inputs:
        raise ValueError("inputs must be a non-empty list of CSV paths or filenames")
    resolved_inputs = [str(_safe_input_path(str(x))) for x in raw_inputs]

    out_root = _safe_under_runs(args.get("out_root"), DEFAULT_OUT_ROOT)
    out_root.mkdir(parents=True, exist_ok=True)
    mem_store = _safe_under_runs(args.get("memory_store"), out_root / "memory_store.json")

    modality = str(args.get("modality") or "physiology")
    agent_id = str(args.get("agent_id") or "tessera_worker")
    budget = max(4, min(int(args.get("budget") or 14), 20))
    timeout_s = max(30, min(int(args.get("step_timeout") or 60), 180))

    cmd = [
        PY_BIN, str(ROOT / "run.py"),
        ep_name,
        *[arg for p in resolved_inputs for arg in ("--input", p)],
        "--out-root", str(out_root),
        "--memory-store", str(mem_store),
        "--modality", modality,
        "--agent-id", agent_id,
        "--skills",
        "--search",
        "--base-url", LOCAL_BASE_URL,
        "--model", LOCAL_MODEL,
        "--budget", str(budget),
        "--timeout", str(timeout_s),
        "--task", task,
    ]
    if args.get("online", True):
        cmd.append("--online")
    if args.get("thinking", True):
        cmd.append("--thinking")

    res = _run_cmd(cmd, timeout=1800)
    _render_trace(out_root)

    ep_dir = out_root / ep_name
    mem_json = json.loads((ep_dir / "memory.json").read_text(encoding="utf-8")) if (ep_dir / "memory.json").is_file() else None
    commit_json = json.loads((ep_dir / "memory_commit.json").read_text(encoding="utf-8")) if (ep_dir / "memory_commit.json").is_file() else None
    return {
        "returncode": res["returncode"],
        "episode_dir": str(ep_dir.relative_to(ROOT)),
        "trace_path": str((ep_dir / "trace.html").relative_to(ROOT)) if (ep_dir / "trace.html").is_file() else None,
        "memory_store_path": str(mem_store.relative_to(ROOT)),
        "memory_commit": commit_json,
        "note": (mem_json or {}).get("note"),
        "artifacts": (mem_json or {}).get("artifacts"),
        "stderr_tail": res["stderr_tail"] if res["returncode"] != 0 else "",
    }


TOOLS: list[dict[str, Any]] = [
    {
        "name": "tessera_list_workspace",
        "description": "List available curated HPAP CSVs, aggregate metadata catalogs, existing memory_store.json files, and active local model endpoint.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "tessera_query_memory",
        "description": "Query TESSERA's SHA-256 verified MemoryStore (claims, lessons, questions, concepts) by keyword, modality, or kind.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "store_path": {"type": "string", "description": "Path under runs/ to memory_store.json (defaults to latest eval store)."},
                "query": {"type": "string", "description": "Keyword filter across title, summary, topic_key."},
                "modality": {"type": "string", "description": "Optional modality filter (e.g. clinical, physiology)."},
                "kind": {"type": "string", "enum": ["claim", "lesson", "question", "concept"]},
                "include_inactive": {"type": "boolean", "default": False},
                "limit": {"type": "integer", "default": 20},
            },
        },
    },
    {
        "name": "tessera_plan_topics",
        "description": "Run TESSERA's Teacher + Local Critic planner (plugins.teacher) on a privacy-verified aggregate metadata_catalog.json and render trace.html.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_name": {"type": "string", "description": "Subdirectory name under out_root (e.g. teacher_20261231)."},
                "out_root": {"type": "string", "description": "Output root under runs/ (default: runs/desk_runs)."},
                "catalog_path": {"type": "string", "description": "Path under runs/ to metadata_catalog.json."},
                "memory_store": {"type": "string", "description": "Path under runs/ to memory_store.json."},
                "provider": {"type": "string", "enum": ["local", "openai"], "default": "local"},
                "model": {"type": "string", "description": "Model id (local official Qwen4 default, or gpt-6.3-astra / gpt-6.1-sol when provider=openai)."},
                "budget": {"type": "integer", "default": 6},
                "online": {"type": "boolean", "default": True},
                "max_cost_usd": {"type": "number", "default": 1.0},
            },
            "required": ["run_name"],
        },
    },
    {
        "name": "tessera_run_episode",
        "description": "Execute a controlled TESSERA Worker episode via run.py on the local single-GPU official Qwen4 with isolated sandbox, skills, SHA-256 verification, MemoryStore commit, and trace.html rendering. Never sends donor data to remote APIs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "episode_name": {"type": "string", "description": "Unique episode folder name (alphanumeric, _, ., -)."},
                "task": {"type": "string", "description": "Full scientific question, statistical design, falsification rule, and plot/memory instructions."},
                "inputs": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of curated CSV filenames (e.g. ['clinical_clean.csv', 'ocr_summary.csv']) or absolute paths.",
                },
                "out_root": {"type": "string", "description": "Output root under runs/ (default: runs/desk_runs)."},
                "memory_store": {"type": "string", "description": "Path under runs/ to memory_store.json."},
                "modality": {"type": "string", "default": "physiology"},
                "agent_id": {"type": "string", "default": "tessera_worker"},
                "budget": {"type": "integer", "default": 14},
                "step_timeout": {"type": "integer", "default": 60},
                "online": {"type": "boolean", "default": True},
                "thinking": {"type": "boolean", "default": True},
            },
            "required": ["episode_name", "task", "inputs"],
        },
    },
]

HANDLERS = {
    "tessera_list_workspace": _tool_list_workspace,
    "tessera_query_memory": _tool_query_memory,
    "tessera_plan_topics": _tool_plan_topics,
    "tessera_run_episode": _tool_run_episode,
}


def _send(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _handle_request(req: dict[str, Any]) -> None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        _send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "tessera", "version": "0.1.0"},
            },
        })
        return

    if method in ("notifications/initialized", "notifications/cancelled"):
        return

    if method == "ping":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        return

    if method == "tools/list":
        _send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        return

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        handler = HANDLERS.get(name)
        if handler is None:
            _send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
                },
            })
            return
        try:
            payload = handler(arguments)
            _send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": False,
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                },
            })
        except Exception as exc:
            _send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                },
            })
        return

    if req_id is not None:
        _send({
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        })


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(req, dict):
            _handle_request(req)


if __name__ == "__main__":
    main()
