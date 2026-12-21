#!/usr/bin/env bash
# Create (once) and update the Python environment used on the Mac Mini, then print its python path.
# Environment lives in $SCDG_HOME/venv (default ~/scdg/venv), outside any git checkout.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
SCDG_HOME="${SCDG_HOME:-$HOME/scdg}"
VENV="$SCDG_HOME/venv"

find_python() {
  for c in python3.13 python3.12 python3.11 /opt/homebrew/bin/python3 python3; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
      command -v "$c"; return 0
    fi
  done
  return 1
}

if [ ! -x "$VENV/bin/python" ]; then
  if ! PY="$(find_python)"; then
    echo "Need Python 3.11 or newer (macOS's built-in python3 is 3.9). Install one with:" >&2
    echo "    brew install python@3.12" >&2
    exit 1
  fi
  mkdir -p "$SCDG_HOME"
  echo "Creating $VENV with $PY" >&2
  "$PY" -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q --upgrade pip >&2
fi
# MLX (Apple GPU) and PyTorch (whose macOS wheels include the Metal / MPS backend), plus the repo itself
"$VENV/bin/python" -m pip install -q -e "$REPO[mlx,torch,dev]" >&2
echo "$VENV/bin/python"
