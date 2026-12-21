# Results

**Run progress:** [`results/PROGRESS.md` on the `progress` branch](https://github.com/pikulsomesh/same-content-different-grammar/blob/progress/results/PROGRESS.md),
rebuilt hourly by the "Run progress" workflow from `configs/expected_runs.yaml` (`python scripts/progress.py` locally).

**Interim analysis:** [`interim/INTERIM.md` on the `progress` branch](https://github.com/pikulsomesh/same-content-different-grammar/blob/progress/interim/INTERIM.md),
rebuilt by the "Analysis" workflow on every push to `results/` on main (`python scripts/interim.py` locally). It runs
the registered pipeline unchanged on the runs eligible so far: finished, not a `-dev`/`-pilot` arm, and trained from a
commit at or after the `prereg-v1` tag (`meta.json: git_sha`). Everything on it is provisional until its arm is complete;
runs left out are listed with the reason.

One run per directory: `results/<arm>/<lang>/<tokenizer>/seed<k>/`, as written by
`python -m scdg.train --out results/<arm>/<lang>/<tokenizer>/seed<k>`:

| File | Content |
| --- | --- |
| `meta.json` | run settings; the analysis needs `total_steps` |
| `curve.jsonl` | one record per evaluation (step 0, then every 5% of training): `test_bits_total`, and `verse_bits`, the bits for every held-out verse in `verse_bits.tsv` order (per-verse learning curves, needed for H4) |
| `verse_bits.tsv` | final checkpoint: `verse_id, bits, tokens, bytes` per held-out verse |

A single `seed<k>.jsonl` file with `step`, `frac` and `item_bits` per checkpoint is also accepted
(see `src/scdg/analysis/schema.py`).

Naming: counterfactual runs use the variant's data-directory name as the language (`eng-cf-sov`,
`hin-cf-identity`, ...) in `bible` or `bible-cf`. Extra translations for gate check G3 go in `bible-xt` as
`<lang>__<translation id>`. Scale arms are `un-5mb`, `un-50mb`, `un-500mb` (G2) and `os-5mb`, `os-smax`.

Compression baseline (registered secondary, prereg section 5): `bible-ngram/<lang>/byte/seed0/`, an
interpolated modified Kneser-Ney byte 5-gram trained on the same training books and scored on the same
held-out verses (`python scripts/ngram_baseline.py`, or the "N-gram baseline" workflow). Same files as a
neural run, with two evaluations: step 0 (uniform over 257 symbols) and step 1 (the trained model).
`bible-ngram-char/` is the exploratory character 5-gram (equal context in characters for every
script). The `-dev` arms score the dev books and are for checks only.

## Rebuilding the analysis

```bash
pip install -e ".[analysis]"              # plus R with lme4, lmerTest, jsonlite for the registered models
python scripts/analyze.py                 # results/ + typology tables -> build/analysis/report.md
python scripts/analyze.py --fake          # the same on synthetic results with known effects
```

`build/analysis/` holds `report.md` (gate G1a–G3, H1–H4 verdicts, robustness checks, rankings),
`summary.json`, `confirmatory.json` (R output), `tables/*.csv`, `model_data/` (the exact inputs to the R
models) and `figures/` (PNG and PDF).
- Runs longer than one hosted job chain: the training step stops at `train_timeout_minutes` (325), the job uploads its
  checkpoint (saved every 30 min) as `ckpt-<run>`, and a re-dispatch with `resume_from_run=<run id>` continues from it.
  Let the collector commit the finished runs first, so the re-dispatch plans only the unfinished ones.
