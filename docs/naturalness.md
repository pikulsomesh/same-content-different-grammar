# Naturalness and translationese checks

Brief §8e and §11. Code: `src/scdg/naturalness/`, scripts: `scripts/naturalness/`, workflow:
`.github/workflows/naturalness.yml`. Install extras with `pip install -e ".[naturalness]"`.

## Naturalness score (Goldfish)

Each language's text is scored with that language's [Goldfish](https://aclanthology.org/2026.lrec-1.300/)
model (`goldfish-models/<iso639-3>_<script>_<size>` on Hugging Face; GPT-2, 512-token context,
trained only on natural web text). Each text is scored as `[CLS] text` and costs its total bits;
longer texts use a strided window (every token predicted once, ≥256 tokens of context after the first
window).

- **`bpb`**: total bits / total UTF-8 bytes over the scored texts.
- **`ref_bpb`**: the same model on length-matched native web text from FineWeb-2
  (`HuggingFaceFW/fineweb-2`, ODC-By; English from `HuggingFaceFW/fineweb`). Length matching
  follows the target's byte-length quantiles, because bits per byte falls with length.
- **`gap_bpb = bpb - ref_bpb`** (and `ratio_bpb`): **the covariate**. Raw `bpb` also reflects how
  good each language's Goldfish model is, so it is not comparable across languages on its own.

Model choice is fixed in `configs/goldfish_models.csv` (largest of 1000mb > 100mb > 10mb > 5mb for
the first matching code; revision pinned). `scripts/naturalness/resolve_goldfish.py` rebuilds it, and
the `check` job in the workflow reruns it and warns if the Hub has changed. The table also records
the model card's training sources and flags Bible exposure (`bible_in_training`: `yes` if a Bible
source is named, `possible` for Glot500 or NLLB data, whose low-resource parts include religious
text, else `no`). A Goldfish model that saw Bible text will make Bible verses look natural, so the
analysis runs a sensitivity check without the `possible` languages.

Resolved Dec 21, 2026: 47 of 50 languages have a model. None exists for K'iche' (`quc`), Inupiaq
(`ipk`) or Assyrian Neo-Aramaic (`aii`); the Classical Syriac model is deliberately not used for `aii`.
Real-model check on the runner: natural sentences cost 1.04 (eng), 1.08 (deu), 1.31 (tur) bits per
byte against 2.24, 2.44, 1.98 for the same words shuffled.

```bash
# Any text (one per line)
python scripts/naturalness/score_naturalness.py --lang deu --input texts.txt --out results/naturalness/x/deu
# A data directory in the Bible contract (test split + 1,000 train verses)
python scripts/naturalness/score_naturalness.py --lang deu --data-dir data/processed/bible --out results/naturalness/bible/deu
python scripts/naturalness/collect_naturalness.py results/naturalness/bible   # -> naturalness.csv
```

On GitHub: dispatch **Naturalness** with `mode=covariates`, `arm=bible`, and a `data_cmd` that builds
`data/processed/bible`. One job per language; results (numbers only, no corpus text) are
pushed to branch `results/naturalness-<arm>-<run id>` as `results/naturalness/<arm>/`, then merged by
PR (main requires the `test` check). `prior_run` takes space-separated run ids whose per-language
artifacts are reused, so a cancelled run can resume and a collect can be redone without rescoring.

## Translation-vs-native classifier

`scripts/naturalness/translationese_test.py` takes JSONL rows `{item, label, text}` (label 0 =
from-spec or native, 1 = translated from English; both versions of an item share `item`).

- Character 1–4-gram TF-IDF + logistic regression; optional Goldfish bits per byte and log length.
- Grouped 5-fold CV by item, so both versions of a spec are always in the same fold.
- Permutation test that swaps labels within items (p for AUC above chance) and an item bootstrap CI.
- **Flag rule (default, to confirm in the pre-registration):** p < 0.05 **and** AUC lower bound
  > 0.60. A flagged language reads as translationese and is regenerated or swapped.

## Caveats

- FineWeb-2 and Goldfish's training data overlap, which lowers `ref_bpb`; the gap is therefore an
  upper bound on unnaturalness. It shifts every text in a language equally.
- Some study languages may have no Goldfish model or no FineWeb-2 config; they get empty cells,
  and the analysis treats the covariate as missing for them.
