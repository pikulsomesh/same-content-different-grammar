# Typology coding changelog

## 2026-12-21: linguist review answers applied

Answers to the 36-question linguist review packet (Q1–Q23 concern typology) were received from Somesh on
December 21, 2026. Values they confirm or correct now carry `review Q<n>` as their source in `config/overrides.csv`.

| Language / rule | Variable | Before | After | Review |
| --- | --- | --- | --- | --- |
| Esperanto | word order, gender, case, alignment, pro-drop | SVO, none, 2, nom-acc, no (unverified) | unchanged, confirmed | Q1–Q4 |
| Iñupiaq | word order, gender, alignment, pro-drop | SOV, none, ergative, yes (unverified) | unchanged, confirmed; SOV flagged as flexible | Q5–Q8 |
| Iñupiaq | case | 8–9 (unverified) | 8–9 (absolutive, relative, locative, ablative, modalis, terminalis, similaris, vialis) | Q9 |
| Bengali | gender, pro-drop | none, yes (unverified) | unchanged, confirmed | Q10–Q11 |
| Bengali | case; alignment | 4 (unverified); empty | 4; **nominative-accusative** | Q12 |
| Assyrian Neo-Aramaic | word order, gender, case, pro-drop | SVO, 2, none, yes (unverified) | unchanged, confirmed | Q13–Q15 |
| Assyrian Neo-Aramaic | alignment | empty | **nominative-accusative (provisional)** | Q16 |
| Assyrian Neo-Aramaic | script type | abjad (Arnett et al.) | **alphabet** (vocalized Syriac) | Q20 |
| Igbo | alignment | neutral (override) | **nominative-accusative** (WALS 98A) | Q23 |
| Agreement-based gender | rule | applied | confirmed | Q17–Q18 |
| Script type by orthography | rule (Uyghur, Korean, Japanese) | applied | confirmed | Q19 |
| Creoles | family | Glottolog (Indo-European) | kept; added `family_creole_sensitivity` | Q21 |
| Case on full NPs; Burmese | rule | applied | confirmed; particles count only as grammatical case markers | Q22 |

## 2026-12-21: morphological type
Added `morph_type`, `morph_type_prereg`, confidence, WALS cross-check, `gender_present`, `case_present` (PR 33).

## 2026-12-20: initial table and defaults
Feature tables, discrepancy report and default coding rules (PRs 5 and 19).
