#!/usr/bin/env bash
# build_opensubs.sh on a GitHub-hosted Ubuntu runner: the ~10 GB of OPUS zips and the N-way files go to
# the runner's large scratch disk (/mnt) instead of the workspace. Used as the train-matrix `data_build`
# for arm os-5mb and by .github/workflows/opensubs-data.yml (which pre-fills the same cache).
set -euo pipefail
SCRATCH=${SCRATCH:-/mnt/scdg}
if [ ! -w "$(dirname "$SCRATCH")" ]; then sudo mkdir -p "$SCRATCH" && sudo chown "$(id -u)" "$SCRATCH"; fi
mkdir -p "$SCRATCH"
df -h "$SCRATCH" .
OPUS_DEST="$SCRATCH/opus" NWAY_DIR="$SCRATCH/nway" bash data/nway/build_opensubs.sh "${1:-data/processed/opensubs}"
