#!/usr/bin/env bash
# UN scale arms on a GitHub-hosted Ubuntu runner: download the six-way corpus, cut the registered
# 5 / 50 / 500 MB slices (data/un/prepare_un_slices.py, defaults), optionally add the H1b English
# variants from a finished "UN counterfactual (H1b)" run, and lay everything out for the trainer
# (data/nway/layout_arms.py) under data/processed/un/<un-5mb|un-50mb|un-500mb>/<lang>/.
#
# Usage: data/un/build_un_hosted.sh [CF_RUN_ID]
#   CF_RUN_ID  id of a successful un-counterfactual.yml run; its un-eng-cf-variants artifact adds
#              eng-cf-<variant> for every variant in scdg.counterfactual.slices.H1B_VARIANTS (identity,
#              xov, sov, consistent_head_final, localshuffle, localshuffle_p25, localshuffle_p10,
#              parsenoise). The variants are accepted
#              only if that run's English slices are byte-identical to the ones cut here (sha256 of
#              every split in both manifests). Needs GH_TOKEN with actions:read. Without it, the six
#              natural languages only.
#
# This exact command string is the train-matrix `data_build` (it is part of the cache key), together
# with data_key_files "data/un/**,data/nway/layout_arms.py". .github/workflows/un-data.yml runs it once
# and pre-fills the caches of all three arms. Raw files and slices live on /mnt; only the trainer
# directories are written to the workspace (about 10 GB in all, 8.5 GB of it un-500mb).
set -euo pipefail
CF_RUN_ID=${1:-}
SCRATCH=${SCRATCH:-/mnt/scdg-un}
OUT=data/processed/un
PY=${PYTHON:-python3}
REPO=${GITHUB_REPOSITORY:-pikulsomesh/same-content-different-grammar}

sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /opt/hostedtoolcache/CodeQL || true
sudo mkdir -p "$SCRATCH" && sudo chown "$(id -u)" "$SCRATCH"
df -h "$SCRATCH" .

bash data/un/download_un6way.sh "$SCRATCH/raw"
SRC=$(dirname "$(find "$SCRATCH/raw" -name UNv1.0.6way.en | head -n 1)")
"$PY" data/un/prepare_un_slices.py --src "$SRC" --out "$SCRATCH/slices"
cp "$SCRATCH/raw/UNv1.0.6way.parts.sha256" "$SCRATCH/slices/"
rm -rf "$SCRATCH/raw"   # ~19 GB

VARIANTS=(--variants)   # none unless a counterfactual run is given
if [ -n "$CF_RUN_ID" ]; then
  mkdir -p "$SCRATCH/cf"
  gh run download "$CF_RUN_ID" -R "$REPO" -n un-eng-cf-variants -D "$SCRATCH/cf"
  gh run download "$CF_RUN_ID" -R "$REPO" -n un-eng-cf-report -D "$SCRATCH/cf/report"
  "$PY" - "$SCRATCH/slices/manifest.json" "$SCRATCH/cf/report/un_manifest.json" <<'PY'
import json, sys
mine, theirs = (json.load(open(p))["splits"] for p in sys.argv[1:3])
bad = [s for s in mine if mine[s]["en"]["sha256"] != theirs.get(s, {}).get("en", {}).get("sha256")]
if bad:
    sys.exit(f"error: the counterfactual run's English slices differ from these ({bad}); rebuild the variants")
print("counterfactual run used identical English slices:", ", ".join(mine))
PY
  tar -C "$SCRATCH/slices" -xzf "$SCRATCH/cf/un-eng-cf.tar.gz"
  VARIANTS=()   # layout_arms.py picks up every eng-cf-* directory
fi

"$PY" data/nway/layout_arms.py --slices "$SCRATCH/slices" --out "$OUT" --copy "${VARIANTS[@]}" \
    --arm un-5mb=train_5MB --arm un-50mb=train_50MB --arm un-500mb=train_500MB
cp "$SCRATCH/slices/manifest.json" "$OUT/manifest.json"
cp "$SCRATCH/slices/UNv1.0.6way.parts.sha256" "$OUT/"
rm -rf "$SCRATCH/slices" "$SCRATCH/cf"
du -sh "$OUT"/un-*
