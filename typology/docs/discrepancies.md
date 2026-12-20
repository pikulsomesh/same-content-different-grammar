# Brief §6 versus the databases: discrepancies and gaps

*Built December 20, 2026 from WALS (World Atlas of Language Structures) CLDF, Grambank v1 CLDF, Glottolog CLDF,
URIEL via lang2vec 1.1.2, and the Arnett, Chang & Bergen (2024) byte-premium table. Commits are pinned in
[`../SOURCES.md`](../SOURCES.md). The evidence for every line below is in
[`../data/brief_evidence.csv`](../data/brief_evidence.csv); raw values with page-level sources are in
[`../data/wals_values.csv`](../data/wals_values.csv) and [`../data/grambank_values.csv`](../data/grambank_values.csv).*

The sample is the revised 50 (Welsh, Kazakh, Mongolian, Georgian, Khmer, Maltese, Basque and Armenian swapped out for
K'iche', Esperanto, Tok Pisin, Dholuo, Iñupiaq, Igbo, Central Kurdish and Azerbaijani). The eight new languages have no
provisional values in the brief, so they appear only under coverage gaps and design issues.

**Status (Dec 20, 2026):** the suggested values and the B-level decisions below are now applied as defaults in
[`../data/features_coded.csv`](../data/features_coded.csv); see [`coding_rules.md`](coding_rules.md).

Severity: **A** = changes a value we would put in the regression, **B** = definitional choice we must make once and
apply to all 50, **C** = wording or refinement only.

## 1. Design issues raised by the checks

| # | Issue | Evidence | Suggested action |
| --- | --- | --- | --- |
| D1 | **Indo-European is 16 of 50 under Glottolog, above the 15 (30%) cap.** The brief counts Haitian Creole and Tok Pisin as creoles, but Glottolog places both under Indo-European (via French and English). By the brief's own labels it is 14. | `glottolog_family` in `features_wide.csv` | Decide which classification the cap and the family random effect use, and say so in the pre-registration. Recommend Glottolog for the random effect (it is citable) and stating that the cap is met under the brief's labels only, or treating creoles as their own level. |
| D2 | **Two controlled pairs are broken by the swaps.** Arabic–Maltese (Maltese removed) and Vietnamese–Khmer (Khmer removed). Austroasiatic is now one language. | brief §6 "Controlled pairs" | Drop or replace these pairs in the pre-registration; Azerbaijani–Turkish is a natural new Turkic pair (same family, both Latin script). |
| D3 | **Family count.** Under Glottolog the sample has 18 top-level families (counting Esperanto as "Artificial Language"); "Niger-Congo" is not a Glottolog family (it uses Atlantic-Congo), "Mongolic" and "Kra-Dai" are named "Mongolic-Khitan" and "Tai-Kadai", and Dholuo is "Nilotic" (Glottolog does not accept Nilo-Saharan). | `glottolog_family` | Use Glottolog names in the paper. |
| D4 | **Database coverage is very uneven.** Of the 28 WALS features selected, 7 languages have none (Esperanto, Iñupiaq, Haitian Creole, Javanese, K'iche', Southern Quechua, Tok Pisin) and Bengali has 5. Grambank has no entry at all for German, Spanish, Urdu, Bengali, Uyghur, Yoruba, Esperanto or Iñupiaq (Northwest Alaska). Esperanto and Iñupiaq are in neither database. | `n_wals_selected`, `n_grambank_selected` | "Code every feature from databases" cannot be met for about 10 languages. Options: (a) restrict the regression to features with full coverage after combining WALS + Grambank, (b) hand-code the gaps from reference grammars with page citations (a job for the linguist co-author), (c) URIEL k-nearest-neighbour imputation, labelled as imputed. Recommend (a) for confirmatory tests plus (b), and never (c) for Esperanto, where neighbours are meaningless. |
| D5 | **WALS 26A ("Prefixing vs. suffixing") ignores infixes and voice morphology**, so Tagalog and Malagasy come out as "Little affixation" despite the brief's "agglutinative, voice system". | `wals_26A` | Don't use 26A alone as a synthesis measure; use 22A (inflectional synthesis) or Grambank's verbal affix features. |
| D6 | **Byte premium has no single source for all 50.** The published tool prefers NLLB, then FLORES, then Bible. FLORES covers 48 of 50 (not K'iche' or Iñupiaq, which are Bible-only), and NLLB and FLORES disagree by >15% for Burmese (5.10 vs 3.51), Somali (1.42 vs 1.14) and Uyghur (2.31 vs 1.96). | `byte_premium.csv` | Recompute on our own aligned Bible verses with `scripts/byte_premium_corpus.py` once the eBible selection is final, and use that as the covariate (same content as training, one source). Keep the published values as a cross-check. |

## 2. Discrepancies with the provisional §6 values

| Language | Column | Brief says | Databases say | Severity | Suggested value |
| --- | --- | --- | --- | --- | --- |
| Greek | Word order | SVO, free | WALS 81A **No dominant order** (81B: SVO or VSO); Grambank: verb-medial, order not fixed | A | No dominant order (SVO/VSO), following WALS 81A/81B |
| English | Gender | None (pronouns only) | WALS 30A **Three**, 31A sex-based, 32A semantic (WALS counts pronoun-only gender); Grambank GB051 = 0 (no gender system) | B | Pick one definition for all 50. If we follow WALS 30A, English = 3; if "agreement beyond pronouns" (Grambank GB051/GB170), English = none. |
| Tagalog | Gender | None | WALS 30A **Two**, sex-based, semantic (Schachter & Otanes 1972: 197–198); Grambank GB051 = "?" | A | Check source pages; probably Spanish-loan adjective pairs (-o/-a). Likely "None" for our purposes, but needs the linguist's call and a note. |
| Haitian Creole | Gender | None | Grambank GB051 = 1: "a small subset of nouns referring to hair type and skin colour are inflected for sexual gender" (Valdman: 16) | C | Keep "None" for gender agreement; note the lexical exception. |
| Burmese | Morphology | Mostly isolating | WALS 20A exclusively concatenative, 26A strongly suffixing, 49A **8–9 cases** (postpositional markers counted as case affixes) | A | Do not call it isolating in a coded variable; use WALS values and note that the analysis depends on treating particles as affixes. |
| Persian | Morphology | Mostly analytic | WALS 22A 4–5 inflectional categories per verb; 26A weakly suffixing; 49A 2 cases | C | "Moderately synthetic, suffixing" |
| Hindi, Urdu | Morphology | Fusional | WALS 98A **tripartite** case alignment; Grambank GB409 = 1 (ergative flagging, perfective) | B | Add split ergativity; it matters for the case/alignment feature and is missing from the brief. |
| Central Kurdish (new) | Morphology | — | Grambank GB409 = 1 (past-tense ergative pattern) | B | Code as split-ergative. |
| Māori | Morphology | Isolating | Grambank GB409 = 1, noted as "limited, residual" ergative marking | C | Keep as accusative/neutral; note. |
| Tamil, Telugu, Malayalam | Gender | Semantic | WALS 30A for Tamil: **Three**, sex-based, semantic; Telugu/Malayalam lack 30A; Grambank GB051 = 1 for all three | C | "3 (semantic, sex-based)" so the column is numeric like the others. |
| Swahili, Zulu | Gender | ~15 noun classes | WALS 30A **Five or more**, non-sex-based | C | Keep the class count from a grammar (WALS caps at "5+"); state the counting rule (singular/plural classes vs genders). |
| Arabic (MSA) | Word order | VSO / SVO | WALS 81A VSO; Grambank verb-initial, fixed | C | VSO in the coded variable; note that SVO is common in modern prose, which is what the Bible translations may use. |
| Tagalog | Word order | Verb-initial | WALS 81A VSO | C | VSO |
| Hungarian | Word order | No dominant | WALS 81A No dominant (81B SOV or SVO) agrees; Grambank says verb-final, not fixed | C | Keep No dominant (WALS) |
| German | Word order | No dominant (verb-second) | WALS 81A No dominant (81B SOV or SVO) agrees; URIEL syntax_knn says SVO | C | Keep. URIEL's binary encoding cannot express "no dominant order", so don't use URIEL for word order where WALS exists. |
| Uyghur | Script | Arabic-based alphabet | Arnett et al. writing type **abjad** (assigned by script, not by orthography) | B | Uyghur's Arabic script writes all vowels, so "alphabet" is linguistically right. Override the tool's script type for Uyghur, and say so. |
| Korean | Script | Hangul | Arnett et al. writing type **abugida** | B | Hangul is usually classed as a featural alphabet written in syllable blocks. Choose one label for the script-type covariate and justify it; recommend "alphabet (featural, syllable blocks)". |
| Japanese | Script | Kanji + kana | Arnett et al.: logography | C | "Mixed (logographic + syllabic)" |
| Haitian Creole, Tok Pisin | Family | Creole | Glottolog: Indo-European | B | See D1 |

Values that agree with the databases are not listed. All case counts in the brief agree with WALS 49A bins
(German 4; Russian and Polish 6–7; Finnish and Hungarian 10 or more). Word order agrees for every other language that
has a database value.

## 3. Notes on the new languages

| Language | What the databases give | Flag |
| --- | --- | --- |
| K'iche' | Grambank: verb-initial, fixed (Duncan; Mondloch); URIEL kNN imputes **SVO** | URIEL's imputation contradicts Grambank. Use Grambank (VOS/verb-initial); K'iche' is commonly described as VOS with frequent SVO. Byte premium is Bible-only (1.45). |
| Esperanto | Nothing in WALS or Grambank | Hand-code from the Fundamento: SVO (flexible), agglutinative, 2 cases (nominative/accusative -n), no grammatical gender, Latin script. |
| Tok Pisin | Grambank only (21 features): verb-medial, no case, no gender | Glottolog family is Indo-European (D1). |
| Dholuo | WALS 15 features, Grambank 21: SVO, no case, no gender | Tonal; consider adding a tone feature since the brief marks tone for other languages. |
| Iñupiaq | WALS has only North Alaskan Inupiatun (4 features, none of ours); no Grambank entry for Northwest Alaska Inupiatun (ISO esk) | Needs full hand coding. Confirm which variety the eBible translation is (ISO esk assumed). |
| Igbo | WALS 20, Grambank 21: SVO, no case, no gender | WALS 98A says "nominative–accusative (marked nominative)", odd for a language without case morphology; probably tone-based. Check. |
| Central Kurdish | WALS 17, Grambank 1 | Split ergativity (see table). Sorani in Arabic script assumed. |
| Azerbaijani | WALS 9 (WALS "aze" does not separate North and South), Grambank 21 | North Azerbaijani in Latin script assumed. |

## 4. What still needs a human

1. The definitional choices marked **B** (gender definition, script-type labels, family classification for creoles).
2. Hand-coding for Esperanto and Iñupiaq, and filling WALS gaps for Bengali, Javanese, K'iche', Quechua, Tok Pisin and
   Haitian Creole from reference grammars (page-cited). A good task for the linguist co-author.
3. Orthographic depth (§5, layer 3) is not in any of these databases and has to be coded by hand.
