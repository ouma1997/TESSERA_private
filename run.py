"""CLI entry point for running an exploration episode."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from config import LLM_BASE_URL, LLM_MODEL, MODALITY_SKILLS
from core.harness import run
from core.llm import is_local_url, make_client
from plugins.bash_sandbox import BashSandboxPlugin
from plugins.memory import MemoryPlugin
from plugins.search import SearchPlugin
from plugins.skills import SkillIndex, SkillsPlugin
from plugins.workspace import EditPlugin, ReadPlugin

DEFAULT_OUT_ROOT = Path.home() / ".local" / "state" / "tessera" / "runs"
SYNTHETIC_COLS = (
    "age_years",
    "male",
    "bmi",
    "cold_ischemia_hours",
    "weighted_purity_pct",
    "islet_viability_percent",
    "c_peptide_ng_ml",
    "hba1c",
)
DEBUG_STARTER = """Test fixture with a broken column name. Repair the error and continue.
```bash
python - <<'PY'
import pandas as pd
df = pd.read_csv('/data.csv')
print(df['age_yr'].mean())
PY
```"""


def _episode_name(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise argparse.ArgumentTypeError("Use a simple episode name.")
    return value


def synthetic_csv(seed: int = 1228, n: int = 160) -> bytes:
    """Small deterministic numeric fixture (no identifiers)."""
    rng = np.random.default_rng(seed)
    factors = rng.normal(size=(n, 3))
    values = factors @ rng.normal(size=(3, len(SYNTHETIC_COLS))) + rng.normal(size=(n, len(SYNTHETIC_COLS))) * 0.4
    values[rng.random(values.shape) < 0.08] = np.nan
    return pd.DataFrame(values, columns=SYNTHETIC_COLS).to_csv(index=False).encode("utf-8")


def prepare_inputs(
    inputs: list[Path],
    *,
    debug_fixture: bool = False,
    split_file: Path | None = None,
    split_key: str = "discovery",
    id_col: str = "donor_id",
    drop_cols: list[str] | None = None,
) -> tuple[bytes | None, dict[str, Path], str]:
    """Build generic sandbox inputs (inline `/data.csv` and/or read-only `/data/*` mounts)."""
    if debug_fixture:
        data = synthetic_csv()
        desc = (
            "Synthetic software fixture at /data.csv. Arbitrary unitless columns: "
            + ", ".join(SYNTHETIC_COLS)
            + ". Debug test: first repair the script to print the mean of age_years, then plot."
        )
        return data, {}, desc

    if not inputs:
        raise ValueError("Pass at least one --input <file|dir> or --debug-fixture.")

    # Single CSV/TSV with optional generic split filtering & column dropping -> /data.csv
    drop = set(drop_cols or [])
    if len(inputs) == 1 and inputs[0].is_file() and inputs[0].suffix.lower() in (".csv", ".tsv"):
        sep = "\t" if inputs[0].suffix.lower() == ".tsv" else ","
        df = pd.read_csv(inputs[0], sep=sep)
        if split_file is not None:
            splits = json.loads(split_file.read_text(encoding="utf-8"))
            allowed = splits[split_key]
            other = {
                item
                for k, v in splits.items()
                if k != split_key and isinstance(v, list)
                for item in v
            }
            if other.intersection(allowed):
                raise ValueError(f"Split '{split_key}' overlaps held-out splits")
            if id_col not in df.columns:
                raise ValueError(f"ID column '{id_col}' not found in {inputs[0]}")
            df = df[df[id_col].isin(allowed)].copy()
            drop.add(id_col)
        if drop:
            df = df.drop(columns=[c for c in drop if c in df.columns])
        data = df.to_csv(index=False).encode("utf-8")
        desc = (
            f"Tabular dataset mounted read-only at /data.csv ({len(df)} rows). "
            f"Fields: {', '.join(df.columns)}. Missing values are unknown."
        )
        return data, {}, desc

    if split_file is not None or drop:
        raise ValueError("--split / --drop-cols apply only to a single CSV/TSV --input.")

    mounts: dict[str, Path] = {}
    for p in inputs:
        resolved = p.expanduser().resolve()
        if not resolved.exists():
            raise FileNotFoundError(f"Input not found: {resolved}")
        if resolved.name in mounts:
            raise ValueError(f"Duplicate input filename: {resolved.name}")
        mounts[resolved.name] = resolved
    desc = "Read-only inputs mounted under /data/: " + ", ".join(f"/data/{k}" for k in sorted(mounts)) + "."
    return None, mounts, desc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=_episode_name)
    parser.add_argument("--input", dest="inputs", action="append", type=Path, default=[], help="Read-only file or directory (repeatable).")
    parser.add_argument("--debug-fixture", action="store_true", help="Use synthetic CSV fixture.")
    parser.add_argument("--split", type=Path, help="Optional JSON split file (for single CSV/TSV --input).")
    parser.add_argument("--split-key", default="discovery", help="Key in --split JSON (default: discovery).")
    parser.add_argument("--id-col", default="donor_id", help="Row ID column used by --split and dropped before mounting.")
    parser.add_argument("--drop-cols", default="", help="Comma-separated columns to drop from single CSV/TSV before mounting.")
    parser.add_argument("--task", default="", help="Optional custom scientific question/instruction.")
    parser.add_argument("--modality", choices=sorted(MODALITY_SKILLS), help="Highlight active modality skill.")
    parser.add_argument("--agent-id", default="", help="Agent author tag for shared memory store.")
    parser.add_argument("--memory-store", type=Path, help="Path to shared memory_store.json for cross-episode evolution.")
    parser.add_argument("--previous", type=_episode_name)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--budget", type=int, default=7)
    parser.add_argument("--timeout", type=int, default=25, help="Per-step bash sandbox timeout in seconds.")
    parser.add_argument("--base-url", default=LLM_BASE_URL, help="OpenAI-compatible /v1 base URL.")
    parser.add_argument("--model", default=LLM_MODEL, help="Model ID served at --base-url.")
    parser.add_argument("--thinking", action="store_true", help="Enable model reasoning (local Qwen4).")
    parser.add_argument("--reasoning-effort", choices=("low", "high", "xhigh"), help="Reasoning effort when --thinking is set.")
    parser.add_argument("--temperature", type=float, default=None, help="Sampling temperature (default: 1.0 with --thinking, else 0.0).")
    parser.add_argument("--max-tokens", type=int, default=None, help="Max output tokens per turn (default: 8192 with --thinking, else 2048).")
    parser.add_argument("--allow-remote", action="store_true", help="Explicitly permit non-loopback endpoints (non-private data only).")
    parser.add_argument("--skills", action="store_true", help="Attach SkillsPlugin.")
    parser.add_argument("--search", action="store_true", help="Attach SearchPlugin.")
    parser.add_argument("--online", action="store_true", help="Allow curated public-term online search.")
    args = parser.parse_args()

    if args.reasoning_effort and not args.thinking:
        parser.error("--reasoning-effort requires --thinking")
    if not is_local_url(args.base_url) and not args.allow_remote:
        parser.error("Remote endpoint requires --allow-remote (never send private clinical data remotely).")
    client = make_client(
        base_url=args.base_url,
        model=args.model,
        allow_remote=args.allow_remote,
        timeout=300 if args.thinking else 120,
        enable_thinking=args.thinking,
        reasoning_effort=args.reasoning_effort,
    )
    if is_local_url(args.base_url) and not client.is_available():
        parser.error(f"Start the configured local model ({args.model}) at {args.base_url}")

    drop_cols = [c.strip() for c in args.drop_cols.split(",") if c.strip()]
    data, mounts, scope = prepare_inputs(
        args.inputs,
        debug_fixture=args.debug_fixture,
        split_file=args.split,
        split_key=args.split_key,
        id_col=args.id_col,
        drop_cols=drop_cols,
    )
    task = (
        args.task.strip()
        or (
            scope
            + " Explore one pattern of variation of your choice. Use visual evidence to decide "
            "what to check numerically. If there is prior work, investigate an unresolved point "
            "or correct a weakness. Report only descriptive exploratory evidence."
        )
    )
    if args.task.strip():
        task = scope + "\n" + args.task.strip()

    args.out_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.out_root.stat().st_mode & 0o077:
        try:
            args.out_root.chmod(0o700)
        except OSError as exc:
            parser.error(f"Cannot set mode 0700 on output directory: {exc}")
        if args.out_root.stat().st_mode & 0o077:
            print(
                f"Warning: filesystem for {args.out_root} does not enforce POSIX 0700 permissions; keep outputs out of git.",
                file=sys.stderr,
            )

    agent_id = args.agent_id.strip() or (f"{args.modality}_agent" if args.modality else "general_agent")
    plugins: list = [BashSandboxPlugin(timeout=args.timeout), ReadPlugin(), EditPlugin()]
    if args.memory_store is not None:
        plugins.append(
            MemoryPlugin(args.memory_store, author_agent=agent_id, modality=args.modality or "general")
        )
    idx = SkillIndex() if (args.skills or args.search) else None
    if args.skills:
        plugins.append(SkillsPlugin(idx, modality=args.modality))
    if args.search:
        plugins.append(SearchPlugin(idx, online=args.online))

    temperature = args.temperature if args.temperature is not None else (1.0 if args.thinking else 0.0)
    max_tokens = args.max_tokens if args.max_tokens is not None else (8192 if args.thinking else 2048)

    out = args.out_root / args.episode
    run(
        client,
        data,
        task,
        out,
        plugins=plugins,
        mounts=mounts,
        previous=args.out_root / args.previous if args.previous else None,
        budget=args.budget,
        starter=DEBUG_STARTER if args.debug_fixture else None,
        temperature=temperature,
        max_tokens=max_tokens,
        memory_store=args.memory_store,
        author_agent=agent_id,
        modality=args.modality,
    )
    print(out / "memory.json")


if __name__ == "__main__":
    main()
