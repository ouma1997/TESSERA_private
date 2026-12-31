#!/usr/bin/env bash
# TESSERA Desk: minimal, 100% decoupled interactive UI on DeepSeek Harness (dsh).
# Delete the entire desk/ directory at any time with zero impact on TESSERA core.
#
#   desk/run_desk.sh                   # web UI at http://127.0.0.1:3081
#   desk/run_desk.sh web --port 3082   # custom port
#
# Single-GPU official Qwen4 server (Seppia :8003, GPU 0 only):
#   tmux new -d -s seppia "cd /mnt/Storage1/wenbo/04.misc/LLM_local/seppia && ./serve_seppia.sh"
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"

export TESSERA_ROOT="$repo"
export TESSERA_PYTHON_BIN="${TESSERA_PYTHON_BIN:-/home/wenbowang/miniconda3/envs/tessera/bin/python}"
export TESSERA_LOCAL_URL="${TESSERA_LOCAL_URL:-http://127.0.0.1:8003/v1}"
export TESSERA_LOCAL_MODEL="${TESSERA_LOCAL_MODEL:-qwen4-35b-a3b-official-ud-iq4_xs}"
export DSH_TELEMETRY_DISABLED=1
export DSH_TELEMETRY_MODE=DISABLED
# Keep dsh state on POSIX home filesystem (NTFS /mnt/Storage1 cannot enforce 0600 on credentials).
export DSH_HOME="${DSH_HOME:-$HOME/.tessera/dsh}"
export LOCAL_LLM_API_KEY="${LOCAL_LLM_API_KEY:-local}"
DSH_VERSION="${DSH_VERSION:-0.2.1-rc.2}"

# Load OPENAI_API_KEY from repo .env into process env only (never written to disk).
if [[ -f "$repo/.env" && -z "${OPENAI_API_KEY:-}" ]]; then
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
    if [[ "$line" =~ ^OPENAI_API_KEY=(.*)$ ]]; then
      val="${BASH_REMATCH[1]}"
      val="${val%$'\r'}"
      val="${val#\"}"; val="${val%\"}"
      val="${val#\'}"; val="${val%\'}"
      export OPENAI_API_KEY="$val"
    fi
  done < "$repo/.env"
fi

workspace="${TESSERA_DESK_WORKSPACE:-$repo/runs/desk_workspace}"
mkdir -p "$workspace" "$DSH_HOME"

cd "$workspace"
profile="${1:-web}"
shift || true
extra_args=()
if [[ "$profile" == "web" ]]; then
  has_port=0
  for arg in "$@"; do
    [[ "$arg" == "--port" || "$arg" == --port=* ]] && has_port=1
  done
  [[ "$has_port" -eq 0 ]] && extra_args+=(--port "${TESSERA_DESK_PORT:-3081}")
fi
exec npx -y "@deepseek-ai/dsh@$DSH_VERSION" "$profile" \
  --patch "$here/tessera.patch.yml" \
  --patch "$here/models.patch.yml" \
  "${extra_args[@]}" "$@"
