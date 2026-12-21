# Results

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

## Rebuilding the analysis

```bash
pip install -e ".[analysis]"              # plus R with lme4, lmerTest, jsonlite for the registered models
python scripts/analyze.py                 # results/ + typology tables -> build/analysis/report.md
python scripts/analyze.py --fake          # the same on synthetic results with known effects
```

`build/analysis/` holds `report.md` (gate G1a–G3, H1–H4 verdicts, robustness checks, rankings),
`summary.json`, `confirmatory.json` (R output), `tables/*.csv`, `model_data/` (the exact inputs to the R
models) and `figures/` (PNG and PDF).
