# Pooled hyperparameter pilot

Tunes the Bible-arm recipe once on English, Turkish and Mandarin (brief §10), then freezes it. The
result and evidence are in `results/sweep/FREEZE.md`.

- `prepare_pilot_data.py`: eBible pilot data (NT, training books only, dev = Mark, no test split).
- `stages.yaml`: the grid of every stage, in the order they ran.
- `grid.py`: expands a stage into a GitHub Actions matrix.
- `aggregate.py`: per-stage and pooled summaries, with the selection rule fixed before any run.
- `.github/workflows/sweep.yml`: write a stage name into `configs/sweep/queue.txt` and push (or
  dispatch the workflow); results are committed to `results/sweep/<stage>/`.

Rebuild the final rankings:

```bash
python scripts/sweep/aggregate.py final-bpe --pool stageA stageB stageC stageCseeds stageD --tokenizer bpe --seed 0
python scripts/sweep/aggregate.py final-byte --pool stageBbyte stageCbyte --tokenizer byte --seed 0
```
