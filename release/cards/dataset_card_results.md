---
license: cc-by-4.0
pretty_name: Same Content, Different Grammar — training curves and per-verse surprisal
tags:
- linguistic-typology
- learning-curves
- small-language-model
- cross-lingual
size_categories:
- n<1K
---

# Same Content, Different Grammar: results

Learning curves and per-item surprisal for every model trained in *Same Content, Different Grammar*
($n_runs runs, $n_langs languages). The files contain numbers only, no source text, so they are released for
every run, including runs whose training text does not allow releasing model weights.

Code: $github_url. The pre-registration is tagged `prereg-v1` there; later changes are dated in
`prereg/DEVIATIONS.md`.

## Contents

```
runs/<arm>/<lang>/<tokenizer>/seed<k>/meta.json       # run record: frozen recipe, data sizes, git commit, hardware
runs/<arm>/<lang>/<tokenizer>/seed<k>/curve.jsonl     # one record per evaluation step (held-out bits, bits per byte, train loss)
runs/<arm>/<lang>/<tokenizer>/seed<k>/verse_bits.tsv  # verse_id, bits, tokens, bytes for every held-out verse
runs.csv                                              # one row per run with its license decision
```

Runs per arm:

| Arm | Runs |
| --- | --- |
$arms_table

Release tier per run (`weights+metrics` means the model is also on the Hub; `metrics-only` means the training
text's license has NoDerivatives or NonCommercial terms; `weights-pending` means the license is still
being checked, so weights wait while metrics are already here; the n-gram baselines are `metrics-only`
because they have no model file):

| Tier | Runs |
| --- | --- |
$tiers_table

## Rebuilding every figure

```bash
git clone $github_url && cd same-content-different-grammar
python scripts/reproduce.py --from-results <path to this dataset>
```

## License

CC BY 4.0 for the metric files. Verse identifiers (`GAL 1:1`, …) are standard references, not text.
Training-data attribution for each run is in `runs.csv` and in the repository's `release/LICENSES.md`.

## Citation

```bibtex
@misc{mohapatra2026scdg,
  title  = {Same Content, Different Grammar: What Grammar Costs Small Language Models When Content Is Held Fixed},
  author = {Mohapatra, Somesh},
  year   = {2026},
  note   = {arXiv preprint, identifier to be added}
}
```
