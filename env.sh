#!/usr/bin/env bash
# Usage:  source ./env.sh      (run it from the project root, or give its full path)
# Sends pip's cache, the Hugging Face cache and temp files to the project drive
# so the system drive stays free. It also activates the venv when one exists.
# It does NOT set HF_HUB_OFFLINE: set that yourself (HF_HUB_OFFLINE=1) when running the
# assistant, and leave it unset while downloading models.

_ENV_FILE="${BASH_SOURCE[0]:-$0}"
ASSISTANT_ROOT="$(cd -P "$(dirname "$_ENV_FILE")" && pwd -P)"
export ASSISTANT_ROOT

export PIP_CACHE_DIR="$ASSISTANT_ROOT/.cache/pip"
export HF_HOME="$ASSISTANT_ROOT/.cache/huggingface"
export TMPDIR="$ASSISTANT_ROOT/.cache/tmp"
mkdir -p "$PIP_CACHE_DIR" "$HF_HOME" "$TMPDIR"

if [ -f "$ASSISTANT_ROOT/.venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "$ASSISTANT_ROOT/.venv/bin/activate"
fi

echo "Project root: $ASSISTANT_ROOT"
