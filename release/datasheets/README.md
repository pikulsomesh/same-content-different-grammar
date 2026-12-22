# Datasheets

One datasheet per training corpus, following the questions of Gebru et al. (2021), *Datasheets for
Datasets* (CACM 64(12)): motivation, composition, collection, preprocessing, uses, distribution and
maintenance. Model cards (`release/cards/model_card.md`, filled from each run's `meta.json` by
`scdg.release.cards`) link to the datasheet of their training corpus.

| Datasheet | Corpus | Arms | Released by this project |
| --- | --- | --- | --- |
| [bible.md](bible.md) | New Testament, 50 languages + 2 script controls | `bible`, `bible-ngram*`, `bible-llama` | Rebuild scripts, metrics; weights where the translation's license allows (36 + controls) |
| [bible-second-translations.md](bible-second-translations.md) | Second translations of 8 languages (gate G3) | `bible-xt` | Rebuild scripts, metrics, weights (all 8 are public domain or CC BY-SA) |
| [un-slices.md](un-slices.md) | UN Parallel Corpus v1.0, six-way, 5 / 50 / 500 MB | `un-5mb`, `un-50mb`, `un-500mb` | Rebuild scripts, manifest, metrics, weights (CC BY 4.0 with UN acknowledgement) |
| [opensubtitles.md](opensubtitles.md) | OpenSubtitles v2018 via OPUS, 10-way English pivot | `os-5mb`, `os-smax` | Rebuild scripts and metrics only; **no weights, no text** |
| [counterfactual-variants.md](counterfactual-variants.md) | Rule-based grammar rewrites of the English, Hindi and Turkish Bible (and UN English) | `bible-cf`, UN `eng-cf-*`, RQ4 | Rebuild scripts and metrics; weights follow the source text (Turkish: metrics only) |

**No training text is redistributed by this project, for any corpus.** Every datasheet describes text that
users rebuild themselves from the original source with the scripts in `data/`. The release tier of each
corpus follows `release/LICENSES.md`; the per-language table is `release/bible_licenses.csv`.

The synthetic corpus (Phase 2, only if the gate calls for it) has its own card template,
`release/cards/dataset_card_synthetic.md`; the released metrics dataset has `release/cards/dataset_card_results.md`.

Status: drafted December 21 and updated December 22, 2026 from the repository. Numbers marked *after the real build*
are filled from the build manifests once they are committed.
