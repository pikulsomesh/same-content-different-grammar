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

**Reviewed values.** Two linguists answered the review packet (December 21, 2026; see `CHANGELOG.md`). Where both agree, they confirmed or
corrected the hand-coded values for Esperanto, Iñupiaq, Bengali and Assyrian Neo-Aramaic and the table-wide rules above.
Those values carry `review Q<n>` as their source. Values marked `hand: standard grammar` have not been reviewed.

**Family sensitivity.** The reviewer agreed with keeping Glottolog families (Q21) and suggested a sensitivity analysis
with creoles as their own group. `family_creole_sensitivity` is the Glottolog family except that Haitian Creole and
Tok Pisin are "Creole".

**Sensitivity alternatives.** Where the two reviewers disagreed, the conservative value is coded and the other is
recorded in `config/sensitivity.csv`. `features_coded.csv` carries `alignment_alt`, `script_type_alt`, `case_alt`,
`case_present_alt`, `morph_type_alt`, `morph_type_prereg_alt` and `family_alt`: equal to the primary value except for
the listed languages. Re-run any confirmatory model with the `_alt` columns and report both.

## Morphological type

WALS and Grambank have no single "morphological type" feature: WALS 20A (fusion), 21A (exponence), 22A (inflectional
synthesis) and 26A (prefixing vs. suffixing) each cover one dimension, and only for about 27 of our 50 languages. So
`morph_type` is the traditional classification, hand-coded in `config/morph_type.csv` with a confidence level
(high / medium / low) and a note, and **cross-checked automatically against WALS**: `morph_type_wals_conflict` names
every WALS value that points the other way.

| Column | Values |
| --- | --- |
| `morph_type` | agglutinative, fusional, isolating, root-and-pattern, polysynthetic |
| `morph_type_prereg` | the pre-registration's categories: polysynthetic becomes "other" (Iñupiaq only, after review) |
| `morph_type_confidence` | high / medium / low. **Low:** Bengali, Odia, Persian, Burmese, Hausa, Igbo, Dholuo, Guarani. Run H2 with and without these as a robustness check |
| `wals_20A`, `wals_21A`, `wals_22A`, `wals_26A` | the raw WALS values, for the reader |

Known conflicts, all expected: Burmese (WALS counts postpositional particles as affixes), Indonesian (WALS 20A covers
inflection only, and Indonesian morphology is mostly derivational), Tagalog and Malagasy (WALS 26A ignores infixes and
voice affixes), Finnish (case and number partly cumulative), Hausa and Yoruba (WALS 22A counts particles).

`gender_present` and `case_present` are yes/no versions of `gender` and `case` (any value other than "none" is yes).
Counts marked `hand: standard grammar` come from standard reference descriptions and were not checked by a linguist.

## Continuous Grambank indices

The categorical type is coarse, so `features_coded.csv` also carries two continuous scores computed from all of
Grambank (not only the features above), following the feature weights in Grambank's `parameters.csv` used by
Skirgård et al. (2023):

| Column | Definition | Reads as |
| --- | --- | --- |
| `grambank_fusion` | Weighted share of grammatical marking that is bound rather than free. Features with Boundness = 1 count as answered; 0.5 at half weight; Boundness = 0 (free particles, auxiliaries, adpositions) reverse-coded | Amount of bound morphology (synthesis); 0 = all free markers, 1 = all bound. **Not** fusional vs agglutinative |
| `grambank_flexivity` | Share of the 30 Flexivity features (allomorphy, stem alternation, suppletion) answered "yes" | Closest Grambank proxy for fusional vs agglutinative: Romance/Slavic/Greek 0.40–0.60, Turkic 0.03, Finnish 0.07, Hungarian 0.11 |
| `*_n` | Number of binary answers the score is based on | Treat scores with fusion_n < 40 or flexivity_n < 10 as unreliable (Zulu, Javanese) |

Only "0"/"1" answers are used; "?" is skipped. Nine languages have no Grambank entry and so no score: German,
Spanish, Urdu, Bengali, Uyghur, Yoruba, Esperanto, Iñupiaq and Assyrian Neo-Aramaic. Use the scores as a continuous
covariate or a robustness check for H2, not as the pre-registered categorical predictor.
