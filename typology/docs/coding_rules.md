# Coding rules for `data/features_coded.csv`

Default decisions, applied to all 50 languages (December 20, 2026). They were taken without waiting for review so that
the analysis can proceed; change them with a PR that edits `config/overrides.csv` or `scripts/code_features.py` and
says why. Every coded value records its source in the matching `*_source` column.

**Precedence.** `config/overrides.csv` (decisions below and hand coding), then WALS (World Atlas of Language
Structures), then Grambank. URIEL k-nearest-neighbour imputations are never used for coded values.

| Variable | Rule | Consequence |
| --- | --- | --- |
| `word_order` | WALS 81A; if missing, Grambank GB131–GB133 when exactly one verb position is coded | Greek and Hungarian are "no dominant order"; K'iche' is "verb-initial" |
| `gender` | **Agreement-based gender:** a language has gender only if nouns fall into classes that trigger agreement beyond personal pronouns (Grambank GB051/GB053). The count comes from WALS 30A. | English, Tagalog and Haitian Creole are "none", although WALS 30A gives English 3 and Tagalog 2 |
| `case` | Case on full noun phrases: WALS 49A bin, else Grambank GB070 (present/absent) | English is "none" (WALS counts pronoun case) |
| `alignment` | WALS 98A; Grambank GB409 where WALS is missing; split ergativity written explicitly | Hindi and Urdu are "split-ergative" |
| `pro_drop` | Grambank GB522 (direct question about omitting S/A), else WALS 101A ("obligatory pronouns" = no) | |
| `script_type` | Arnett, Chang & Bergen (2024), overridden **by orthography** where it differs from the script's default | Uyghur and Korean are "alphabet", Japanese is "mixed" |
| family | **Glottolog** top-level family for the family random effect | Haitian Creole and Tok Pisin are Indo-European; with Assyrian Neo-Aramaic in place of Central Kurdish, Indo-European is 15 of 50, meeting the brief's 30% cap |
| variety | Features are coded for the variety of the Bible text (`text_iso639_3`), using the closest database entry when that variety is missing | See `code_notes` in `config/languages.csv` |

**Reviewed values.** The linguist review packet (answers received December 21, 2026; see `CHANGELOG.md`) confirmed or
corrected the hand-coded values for Esperanto, Iñupiaq, Bengali and Assyrian Neo-Aramaic and the table-wide rules above.
Those values carry `review Q<n>` as their source. Values marked `hand: standard grammar` have not been reviewed.

**Family sensitivity.** The reviewer agreed with keeping Glottolog families (Q21) and suggested a sensitivity analysis
with creoles as their own group. `family_creole_sensitivity` is the Glottolog family except that Haitian Creole and
Tok Pisin are "Creole".

**Igbo alignment** follows WALS 98A (nominative-accusative, marked nominative) on the reviewer's advice (Q23), although
Igbo has no case morphology (`case` = none).

**Provisional:** Assyrian Neo-Aramaic alignment (Q16) is the least secure value and should be checked against the
Bible text. Iñupiaq and Assyrian Neo-Aramaic word order are flagged in their notes for the same check.

"present, count not coded" means Grambank says the feature exists but no source gives a count. These and empty cells
are the hand-coding to-do list.

## Morphological type

WALS and Grambank have no single "morphological type" feature: WALS 20A (fusion), 21A (exponence), 22A (inflectional
synthesis) and 26A (prefixing vs. suffixing) each cover one dimension, and only for about 27 of our 50 languages. So
`morph_type` is the traditional classification, hand-coded in `config/morph_type.csv` with a confidence level
(high / medium / low) and a note, and **cross-checked automatically against WALS**: `morph_type_wals_conflict` names
every WALS value that points the other way.

| Column | Values |
| --- | --- |
| `morph_type` | agglutinative, fusional, isolating, root-and-pattern, polysynthetic |
| `morph_type_prereg` | the pre-registration's categories: polysynthetic becomes "other" (Iñupiaq, Eastern Bolivian Guarani) |
| `morph_type_confidence` | high / medium / low. **Low:** Bengali, Odia, Persian, Burmese, Hausa, Igbo, Dholuo, Guarani. Run H2 with and without these as a robustness check |
| `wals_20A`, `wals_21A`, `wals_22A`, `wals_26A` | the raw WALS values, for the reader |

Known conflicts, all expected: Burmese (WALS counts postpositional particles as affixes), Indonesian (WALS 20A covers
inflection only, and Indonesian morphology is mostly derivational), Tagalog and Malagasy (WALS 26A ignores infixes and
voice affixes), Finnish (case and number partly cumulative), Hausa and Yoruba (WALS 22A counts particles).

`gender_present` and `case_present` are yes/no versions of `gender` and `case` (any value other than "none" is yes).
Counts marked `hand: standard grammar` come from standard reference descriptions and were not checked by a linguist.
