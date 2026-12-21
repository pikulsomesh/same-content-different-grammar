# Typology coding changelog

## 2026-12-21: writing-system covariates
Added `data/writing_system.csv` and `config/writing_system.csv` (script, script type with sources, bytes per character, word spacing, grapheme inventory, vowel pointing) for the 50 languages and the two script controls, measured on the processed Bible training text. Rules in `docs/writing_system.md`. No coded value changed.

## 2026-12-21: linguist review answers applied

Two reviewers answered the 36-question linguist review packet (Q1–Q23 concern typology); answers received from Somesh
on December 21, 2026. Only changes **both reviewers agree on** are applied; values they confirm now carry `review Q<n>`
as their source in `config/overrides.csv`. Disputed items are held until the packet thread sends a reconciled list.

| Language / rule | Variable | Before | After | Review |
| --- | --- | --- | --- | --- |
| Esperanto | word order, gender, case, alignment, pro-drop | SVO, none, 2, nom-acc, no (unverified) | unchanged, confirmed | Q1–Q4 |
| Iñupiaq | word order, gender, alignment, pro-drop | SOV, none, ergative, yes (unverified) | unchanged, confirmed; SOV flagged as flexible | Q5–Q8 |
| Iñupiaq | case | 8–9 (unverified) | 8–9 (absolutive, relative, locative, ablative, modalis, terminalis, similaris, vialis) | Q9 |
| Bengali | gender, pro-drop | none, yes (unverified) | unchanged, confirmed | Q10–Q11 |
| Bengali | case; alignment | 4 (unverified); empty | 4; **nominative-accusative** | Q12 |
| Assyrian Neo-Aramaic | word order, gender, case, pro-drop | SVO, 2, none, yes (unverified) | unchanged, confirmed | Q13–Q15 |
| Agreement-based gender | rule | applied | confirmed | Q17–Q18 |
| Script type by orthography | rule (Uyghur, Korean, Japanese) | applied | confirmed | Q19 |
| Case on full noun phrases | rule | applied | confirmed | Q22 |
| Creoles | family | Glottolog (Indo-European) | kept; added `family_creole_sensitivity` (both reviewers support a creole grouping, as main or sensitivity) | Q21 |

**Reviewer splits, reconciled (primary value + sensitivity alternative in `config/sensitivity.csv`):**

| Item | Primary (coded) | Sensitivity alternative | Review |
| --- | --- | --- | --- |
| Assyrian Neo-Aramaic alignment | split-ergative (Khan 2016) | nominative-accusative | Q16 |
| Vocalized Syriac script type | abjad (vocalized abjad) | alphabet | Q20 |
| Creoles (Haitian Creole, Tok Pisin) family | Glottolog Indo-European | Creole | Q21 |
| Burmese case | 8–9 cases (WALS 49A, with caveat) | none | Q22 |
| Igbo alignment | neutral (Grambank GB070 = 0) | nominative-accusative (WALS 98A) | Q23 |

**Morphological type (Q37–Q44).** Agreed by both reviewers: Burmese isolating, Igbo agglutinative, Eastern Bolivian
Guarani **polysynthetic → agglutinative** (Iñupiaq is now the only "other"). Split, primary kept with an alternative:
Bengali fusional (alt. agglutinative), Odia fusional (alt. agglutinative), Persian agglutinative (alt. fusional), Hausa
isolating (alt. fusional), Dholuo fusional (alt. isolating). All eight stay low-confidence. Citations: Thompson 2010,
Neukom & Patnaik 2003, Jenny & Hnin Tun 2016, Newman 2000, Tucker 1994.

Reviewed hand-coded values now have source `hand: linguist-reviewed (2 reviewers, Q<n>; <citation>)`.

**Grambank fusion and flexivity indices** added (reviewer critique on PR 42): continuous per-language scores in
`data/grambank_indices.csv` and `features_coded.csv`.

## 2026-12-21: morphological type
Added `morph_type`, `morph_type_prereg`, confidence, WALS cross-check, `gender_present`, `case_present` (PR 33).

## 2026-12-20: initial table and defaults
Feature tables, discrepancy report and default coding rules (PRs 5 and 19).
