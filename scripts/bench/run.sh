#!/usr/bin/env bash
# Mac Mini throughput benchmark, one command (brief §19 step 8):
#
#     bash scripts/bench/run.sh            # full run, about 30-45 minutes
#     bash scripts/bench/run.sh --quick    # ~10M main size only, about 10 minutes
#
# Sets up Python (MLX + PyTorch) in ~/scdg/venv on first use, keeps the Mac awake while it
# runs, and writes results/bench/<UTC time>-<full|quick>.{md,json}. Close other heavy apps first.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY="$(bash scripts/mac/ensure_env.sh)"
"$PY" - <<'PY'
import mlx.core as mx, torch
print(f"MLX {mx.__version__} on {mx.default_device()}; PyTorch {torch.__version__}, MPS available: {torch.backends.mps.is_available()}")
PY
if [ "$(uname)" = "Darwin" ]; then
  exec caffeinate -i "$PY" scripts/bench/bench.py "$@"
fi
exec "$PY" scripts/bench/bench.py "$@"
