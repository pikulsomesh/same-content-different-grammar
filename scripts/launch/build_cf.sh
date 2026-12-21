#!/usr/bin/env bash
# Build the English/Hindi Bible counterfactual variants on a runner (needs Hugging Face for Stanza models).
# Writes data/processed/bible/<lang>-cf-<variant>/ next to the natural Bible corpus; compare each
# variant with <lang>-cf-identity (parsed and re-rendered), never with the raw <lang> directory.
set -euo pipefail
ROOT=${1:-data/processed/bible}
LANGS=${CF_LANGS:-"eng hin tur"}
pip install -q "torch==2.9.1" --index-url https://download.pytorch.org/whl/cpu  # CPU wheel; Stanza 1.15 models need torch < 2.16
pip install -q -e ".[counterfactual]"
[ -d "$ROOT/eng" ] || python data/bible/prepare_bible.py all --out "$ROOT"
export SCDG_THREADS=2 OMP_NUM_THREADS=2   # parses run side by side on a 4-core runner
pids=()
for l in $LANGS; do
  (
    python -m scdg.counterfactual.parse --lang "$l" --src "$ROOT/$l" --out "data/processed/conllu/bible/$l" \
      --splits train,dev,test
    python -m scdg.counterfactual.build --lang "$l" --src "$ROOT/$l" \
      --parsed "data/processed/conllu/bible/$l" --out-root "$ROOT"
  ) > "cf-$l.log" 2>&1 &
  pids+=($!)
done
status=0
for p in "${pids[@]}"; do wait "$p" || status=1; done
tail -n 20 cf-*.log
ls -d "$ROOT"/*-cf-* | xargs -n1 basename
exit $status
