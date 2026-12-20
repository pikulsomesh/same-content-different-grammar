#!/usr/bin/env bash
# Run the Mac Mini training queue until it is empty (or MAX_HOURS), resuming any interrupted job.
# Called by .github/workflows/mac-queue.yml on the self-hosted runner; also fine to run by hand.
#
#   QUEUE      queue file            (default configs/mac_queue.toml)
#   MAX_HOURS  stop cleanly after    (default 118: under GitHub's 5-day self-hosted job limit)
#   HOST_LOCK  lock shared with other projects on this Mac (default /Users/Shared/gpu-jobs.lock;
#              set to "" to disable)
#   SCDG_HOME  venv, data, runs and queue state (default ~/scdg; outside the checkout)
set -euo pipefail
cd "$(dirname "$0")/../.."
export SCDG_HOME="${SCDG_HOME:-$HOME/scdg}"
PY="$(bash scripts/mac/ensure_env.sh)"
export PATH="$(dirname "$PY"):$PATH"   # so job commands' `python` is the venv's
QSRC="${QUEUE:-configs/mac_queue.toml}"
ARGS=(run --max-hours "${MAX_HOURS:-118}")
if [ -z "${QUEUE:-}" ] && git rev-parse --git-dir >/dev/null 2>&1; then
  # Read the queue from origin/main before every job, so a pushed edit takes effect without
  # waiting for this (possibly days-long) workflow run to end.
  mkdir -p "$SCDG_HOME/queue"
  LIVE="$SCDG_HOME/queue/queue.toml"
  cp "$QSRC" "$LIVE"
  ARGS+=(--queue "$LIVE" --refresh-cmd "git fetch -q origin main && git show origin/main:$QSRC > '$LIVE.new' && mv '$LIVE.new' '$LIVE'")
else
  ARGS+=(--queue "$QSRC")
fi
LOCK="${HOST_LOCK-/Users/Shared/gpu-jobs.lock}"
[ -n "$LOCK" ] && ARGS+=(--host-lock "$LOCK")
if [ "$(uname)" = "Darwin" ]; then
  exec caffeinate -is "$PY" scripts/queue_runner.py "${ARGS[@]}"
fi
exec "$PY" scripts/queue_runner.py "${ARGS[@]}"
