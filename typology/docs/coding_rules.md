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

**Hand-coded values** (`source` starts with `hand:`) were written by Claude from standard descriptions and have not
been checked by a linguist. Those marked `hand: unverified` (Iñupiaq, Bengali, Assyrian Neo-Aramaic) should be checked first.

"present, count not coded" means Grambank says the feature exists but no source gives a count. These and empty cells
are the hand-coding to-do list.
