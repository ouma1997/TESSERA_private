#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/pancreas_mpl}"
export PANCREAS_OUT="${PANCREAS_OUT:-runs/m2_$(date +%Y%m%d_%H%M%S)}"
python -B -c 'from core.llm import LocalQwenClient
if not LocalQwenClient().is_available(): raise SystemExit("Official Qwen unavailable. Check PANCREAS_PORT.")'
mkdir -p "$(dirname "$PANCREAS_OUT")"
mkdir "$PANCREAS_OUT"
python -B -m unittest discover -s tests -v
export PANCREAS_QC="$PANCREAS_OUT/qc"
python -B -m core.skill_qc
python -B run_full.py
python -B -m eval.repeat
python -B -m eval.trajectory_gradient
python -B -m eval.calcium_audit
python -B research.py --llm --steps 4
python -B research.py --llm --steps 4 --freeze
python -B research.py --llm --steps 8 --no-memory --out "$PANCREAS_OUT/no_memory" --freeze
python -B research.py --steps 8 --out "$PANCREAS_OUT/ranking" --freeze
python -B -m eval.llm_control
python -B -m eval.skill_report "$PANCREAS_OUT/exploration" "$PANCREAS_OUT/no_memory"
python -B -m eval.report
