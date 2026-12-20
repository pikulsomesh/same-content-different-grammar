# Results

One JSON-lines file per run: `results/<arm>/<lang>/<tokenizer>/seed<k>.jsonl`, one record per checkpoint. Small files only.

## Launching runs

Every arm runs through one workflow, [`train-matrix.yml`](../.github/workflows/train-matrix.yml)
(Actions → Train matrix → Run workflow), one job per language × tokenizer × seed:

```bash
# Bible arm, BPE, all 50 languages x 3 seeds (150 jobs); then repeat with tokenizers=byte
gh workflow run train-matrix.yml -f arm=bible -f tokenizers=bpe
# Counterfactual arm: parse English/Hindi with Stanza, build every variant, train each against <lang>-cf-identity
gh workflow run train-matrix.yml -f arm=bible-cf -f tokenizers=bpe \
  -f data_build="bash scripts/launch/build_cf.sh data/processed/bible" \
  -f "langs=@glob:data/processed/bible/*-cf-*"
# Mac Mini (self-hosted, label mac-mini): data already on disk, one job at a time
gh workflow run train-matrix.yml -f runs_on=mac-mini -f max_parallel=1 -f data_build= \
  -f arm=un-5mb -f config=configs/un.yaml -f data_root=$HOME/scdg-data/un/5mb -f langs=ara,cmn,eng,fra,rus,spa
```

- The corpus is built once per dispatch by the `plan` job and cached; matrix jobs restore it and never re-download.
- Runs that already have a committed `verse_bits.tsv` are skipped, so re-dispatching fills gaps only (`force` re-runs).
- Each job uploads only `meta.json`, `curve.jsonl` and `verse_bits.tsv`; the `collect` job merges them into one
  `results-<arm>-<run id>` artifact, which is committed here through a pull request. Checkpoints stay on the runner.
- Hosted-runner cap for the whole project is 15 concurrent jobs across all workflows; set `max_parallel` so the sum stays ≤ 15.
