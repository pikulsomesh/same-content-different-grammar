#!/usr/bin/env bash
# H1b scale counterfactual on the Mac Mini (or any machine with Hugging Face access for Stanza models).
# Parses the UN English 500 MB slice + valid + test in N parallel shards with the pinned parser, then
# writes data/processed/un/eng-cf-{identity,sov,consistent_head_final,localshuffle}/{train_5MB,train_50MB,train_500MB,valid,test}.txt
# plus cf_stats.json and the 100-sentence hand-check sample (eng-cf-handcheck/). Same code path as the
# Bible counterfactuals and as .github/workflows/un-counterfactual.yml.
#
# Usage: scripts/launch/build_un_cf.sh [UN_DIR] [SHARDS]     (defaults: data/processed/un, 4)
set -euo pipefail
UN=${1:-data/processed/un}
N=${2:-4}
PARSED=data/processed/conllu/un/en
pip install -q -e ".[counterfactual]"
# Stanza 1.15 models need torch < 2.16 (parse.check_torch); use a separate venv if training needs a newer torch.
[ -f "$UN/en/train_500MB.txt" ] || { echo "run data/un/prepare_un_slices.py first (see data/un/README.md)" >&2; exit 1; }
mkdir -p "$PARSED"
export OMP_NUM_THREADS=$(( $(getconf _NPROCESSORS_ONLN) / N > 0 ? $(getconf _NPROCESSORS_ONLN) / N : 1 ))
pids=()
for ((k = 0; k < N; k++)); do
  if [ -f "$PARSED/parse_meta.$k-of-$N.json" ]; then echo "shard $k done"; continue; fi
  python -m scdg.counterfactual.parse --lang eng --src "$UN/en" --out "$PARSED" \
    --splits train_500MB,valid,test --shard "$k/$N" > "$PARSED/shard$k.log" 2>&1 &
  pids+=($!)
done
status=0
for p in "${pids[@]}"; do wait "$p" || status=1; done
[ $status -eq 0 ] || { tail -n 20 "$PARSED"/shard*.log; exit 1; }
python -m scdg.counterfactual.slices --src "$UN/en" --ids "$UN/ids" --parsed "$PARSED" --out-root "$UN"
