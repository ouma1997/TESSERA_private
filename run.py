"""Minimal CLI runner for the plugin-driven DeepSeek-style agent harness."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from config import LLM_BASE_URL
from core.harness import run
from core.llm import LocalQwenClient
from loaders.clinical import load_dataset
from plugins.bash_sandbox import BashSandboxPlugin
from plugins.search import SearchPlugin
from plugins.skills import SkillIndex, SkillsPlugin

ROOT = Path.home() / ".local" / "state" / "tessera" / "clinical"
DEBUG = """Test fixture with a broken column name. Repair the error and continue.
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", type=_episode_name)
    parser.add_argument("--previous", type=_episode_name)
    parser.add_argument("--skills", action="store_true", help="Attach SkillsPlugin.")
    parser.add_argument("--search", action="store_true", help="Attach SearchPlugin.")
    parser.add_argument("--online", action="store_true", help="Allow curated public-term online search.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local-data", action="store_true")
    mode.add_argument("--debug-fixture", action="store_true")
    args = parser.parse_args()

    if not re.fullmatch(r"http://127\.0\.0\.1:\d+/v1", LLM_BASE_URL):
        parser.error("Only a loopback model is supported")
    client = LocalQwenClient()
    if not client.is_available():
        parser.error("Start the configured local vision-enabled model")

    data, task = load_dataset(real=args.local_data)
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    if ROOT.stat().st_mode & 0o077:
        parser.error("Use a private clinical output directory")
    if args.debug_fixture:
        task += " Debug test: your first repair must print the mean of age_years, then plot."

    plugins: list = [BashSandboxPlugin()]
    idx = SkillIndex() if (args.skills or args.search) else None
    if args.skills:
        plugins.append(SkillsPlugin(idx))
    if args.search:
        plugins.append(SearchPlugin(idx, online=args.online))

    out = ROOT / args.episode
    run(
        client,
        data,
        task,
        out,
        plugins=plugins,
        previous=ROOT / args.previous if args.previous else None,
        starter=DEBUG if args.debug_fixture else None,
    )
    print(out / "memory.json")


if __name__ == "__main__":
    main()
