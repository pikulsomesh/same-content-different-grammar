# Typology coding changelog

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

**Held (reviewers disagree), unchanged for now:**

| Item | Reviewer 1 | Reviewer 2 | Current value |
| --- | --- | --- | --- |
| Assyrian Neo-Aramaic alignment (Q16) | nominative-accusative, split only if the text shows it | split (ergative-like in past/perfective; Khan 2016) | empty |
| Vocalized Syriac script type (Q20) | alphabet | abjad (vowel diacritics are optional overlays) | abjad (Arnett et al.) |
| Creoles as main family grouping (Q21) | keep Glottolog Indo-European | own "creole" group | Glottolog, with sensitivity column |
| Burmese particles as case (Q22) | count when they mark grammatical case | clitics/postpositions, not case | 8–9 cases (WALS 49A) |
| Igbo alignment (Q23) | nominative-accusative (WALS 98A) | neutral (Grambank GB070 = 0) | neutral |

## 2026-12-21: morphological type
Added `morph_type`, `morph_type_prereg`, confidence, WALS cross-check, `gender_present`, `case_present` (PR 33).

## 2026-12-20: initial table and defaults
Feature tables, discrepancy report and default coding rules (PRs 5 and 19).
