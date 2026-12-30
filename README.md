# TESSERA

Minimal plugin-driven DeepSeek-style agent harness for local scientific exploration.

## Layout

- `core/llm.py` — local OpenAI-compatible Qwen4 client with privacy egress guard.
- `core/harness.py` — agent loop speaking only the `Plugin` interface (`name`, `prompt_hint`, `run`).
- `plugins/bash_sandbox.py` — Bubblewrap isolated bash + Python execution + `plot.png` return.
- `plugins/skills.py` — lookup for `research_skills/` and `pancreas_analysis_skills/`.
- `plugins/search.py` — curated public-term literature search (local bibliography + optional `--online`).
- `loaders/` — read-only clinical and physiology dataset loaders.
- `run.py` — CLI entry point.

## Run

```bash
python -B -m unittest discover -s tests -v
export PANCREAS_PORT=18003
python -B run.py demo-01 --debug-fixture --skills --search
python -B run.py clin-01 --local-data --skills --search
```
