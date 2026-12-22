#!/usr/bin/env bash
# Synthetic counterfactual arm (synth-cf; prereg section 2 replication of H4 and H2b): fetch and check the synthetic
# corpus (build_synth.sh), then parse the synthetic English, Hindi and Turkish documents and build the same
# grammar variants the Bible counterfactual arm uses (build_cf.sh, unchanged transforms) next to them:
#   data/processed/synth/<lang>-cf-<variant>/
# Last, every variant of a base language must fit the frozen context: a document over it in any variant is
# dropped from all variants of that base (synth_preflight.py --langs), so each variant still pairs with its identity.
#
#   bash scripts/launch/build_synth_cf.sh [release-tag]
set -euo pipefail
TAG=${1:-synth-corpus-v1}
ROOT=data/processed/synth
bash scripts/launch/build_synth.sh "$TAG"
# Synthetic documents are kept in every language, so no Bible build is needed: build_cf.sh skips prepare_bible.py
# when $ROOT/eng exists.
CF_LANGS=${CF_LANGS:-"eng hin tur"} bash scripts/launch/build_cf.sh "$ROOT"
for l in ${CF_LANGS:-eng hin tur}; do
  vs=$(ls -d "$ROOT/$l"-cf-* 2>/dev/null | xargs -n1 basename | paste -sd, -)
  [ -n "$vs" ] || { echo "::error::no $l-cf-* variants built"; exit 1; }
  python scripts/launch/synth_preflight.py "$ROOT" --langs "$vs" --config configs/bible.yaml \
    --report "preflight-$l-cf.json"
done
du -sh "$ROOT"
