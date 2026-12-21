# Typology

Typological feature tables for the 50 languages, coded from the World Atlas of Language Structures (WALS), Grambank
and URIEL (via lang2vec), plus the byte premium of each language. WALS features are identified by chapter
(e.g. 81A = order of subject, object and verb).

## Rebuild

```bash
bash typology/scripts/fetch_sources.sh .cache/typology          # pinned clones + lang2vec 1.1.2
python typology/scripts/build_typology.py --data .cache/typology --out typology/data
python typology/scripts/brief_evidence.py --data typology/data
python typology/scripts/code_features.py --data typology/data
```

## Files

| File | What it is |
| --- | --- |
| `config/languages.csv` | The 50 languages with ISO 639-3, Glottocode, WALS code (and fallback), byte-premium code, ISO 15924 script, and the brief's provisional §6 values. Must stay in sync with `data/languages.csv` once that exists. |
| `data/wals_values.csv` | Long table: every selected WALS feature per language, with chapter number, value label and the WALS source citation (page-level). `is_fallback=true` marks a value taken from a closely related WALS entry (Hindi for Urdu, Cuzco for South Bolivian Quechua, Paraguayan Guarani for Eastern Bolivian Guarani, North Alaskan for Northwest Alaska Inupiatun). |
| `data/grambank_values.csv` | Long table of selected Grambank features (word order, gender, case, alignment, pro-drop, politeness) with sources. |
| `data/uriel_syntax.csv` | URIEL `syntax_wals` (observed) and `syntax_knn` (k-nearest-neighbour imputed) vectors. Imputed values must be labelled as such wherever used. |
| `data/byte_premium.csv` | Byte premium relative to English from Arnett, Chang & Bergen (2024): the tool's chosen value and the NLLB, FLORES and Bible estimates separately. |
| `data/features_wide.csv` | One row per language: identifiers, Glottolog family, writing type, byte premium, and the main WALS and Grambank features. |
| `data/features_coded.csv` | **Use this for analysis.** One coded value per language for word order, gender, case, alignment, pro-drop, script type and morphological type (plus gender/case presence flags), each with its source. Rules in `docs/coding_rules.md`; overrides in `config/overrides.csv`. |
| `data/grambank_indices.csv` | Continuous Grambank fusion (boundness) and flexivity scores per language, with the number of features behind each. |
| `config/sensitivity.csv` | Values the two linguist reviewers disagreed on: primary (coded) value and the alternative for sensitivity analyses. |
| `data/brief_evidence.csv` | The brief's provisional values side by side with the database evidence. |
| `CHANGELOG.md` | Every change to coded values, with the reason. |
| `docs/discrepancies.md` | Every disagreement between the brief and the databases, coverage gaps, and decisions still needed. |
| `data/writing_system.csv` | Writing-system covariates per language: script, script type, bytes per character, word spacing, grapheme inventory, vowel pointing. Hand-coded part in `config/writing_system.csv`; measured part built by `scripts/writing_covariates.py` from the processed Bible text. Rules in `docs/writing_system.md`. |
| `scripts/byte_premium_corpus.py` | Recomputes byte premium on our own aligned verses (one source for all 50). |

## Features coded

| Layer | WALS | Grambank |
| --- | --- | --- |
| 1. Syntax | 81A, 81B, 82A, 83A, 85A, 86A, 87A, 88A, 89A, 90A, 143A | GB130–GB134, GB136 (order fixed?) |
| 2. Morphology | 20A, 21A, 22A, 26A, 30A, 31A, 32A, 37A, 38A, 44A, 49A, 51A, 98A, 100A | GB030, GB051–GB053, GB170, GB171, GB321, GB070–GB072, GB409, GB079, GB080 |
| 3. Writing system | — (script type and byte premium from Arnett et al. 2024; bytes per character, spacing and grapheme inventory measured on our text, `docs/writing_system.md`) | — |
| 4. Pragmatics | 101A, 45A, 77A, 78A | GB522 (pro-drop), GB415 (politeness) |

Orthographic depth is not in any of these sources and is not coded yet.
