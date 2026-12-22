# Datasheet: Bible arm (New Testament, 50 languages + 2 script controls)

Builder: `python data/bible/prepare_bible.py all` · Selection: `data/bible/selection.csv`, `data/bible/extras.csv` ·
Licenses: `release/bible_licenses.csv` · Covariates: `data/bible/covariates.csv`

## Motivation

- **Purpose.** Train small monolingual language models in 50 typologically diverse languages on text with the
  *same content*, so that differences in how fast and how well each language is learned can be attributed to
  grammar and writing system rather than to what the text says. Primary arm of *Same Content, Different
  Grammar* (pre-registered; `prereg/PREREGISTRATION.md`).
- **Created by** the study author, December 2026, from existing public Bible translations. No funding beyond
  personal compute.

## Composition

- **Instances.** Alignment *units* of the New Testament (NT): one verse, or consecutive verses merged when any
  translation combines them, plus four fixed groups where versification traditions differ. **6,823 units
  covering 7,827 of 7,957 NT verses** (803 units span two or more verses). Every language has text for every
  unit, so line *i* of a split is the same unit in every language.
- **Languages.** 50 languages from 18 families, Indo-European capped at 15 (list and codes: `selection.csv`;
  per-language metadata in the paper appendix). Eight originally planned languages had no openly licensed
  Bible text and were swapped permanently (Dec 20, 2026) for K'iche', Esperanto, Tok Pisin, Dholuo, Iñupiaq,
  Igbo, Assyrian Neo-Aramaic and Azerbaijani.
- **Script controls (outside the 50).** `uig-latn`: the same Uyghur translation in its Latin-script edition
  (primary script-only control). `arb-latn`: the Arabic text romanized losslessly, one Latin letter per
  Arabic code point, built by `scdg.arabic_translit` and checked to invert exactly (secondary control).
- **Splits** (whole books, identical in every language):

  | Split | Books | Units | Share |
  | --- | --- | --- | --- |
  | train | all other NT books, including Mark (the tuning book) | 5,891 | 86.3% |
  | dev | 1TI 2TI TIT 2PE JUD (RQ4 feature selection and pilots only) | 259 | 3.8% |
  | test | GAL EPH PHP COL 1TH 2TH JAS 1PE (registered; not scored before the pre-registration freeze) | 673 | 9.9% |

- **Size.** Training text is 0.65 MB (Mandarin) to 2.85 MB (Burmese) of UTF-8, median 1.03 MB per language (training text of every language is listed in `covariates.csv`);
  the spread is the byte premium (`covariates.csv`, column `byte_premium`). The two script controls have
  0.97 MB (`uig-latn`) and 1.21 MB (`arb-latn`).
- **Dropped for quality (audit, Dec 21).** ROM 12 (18 units, train) and EPH 3 (12 units, test) are dropped in
  every language because the Zulu source repeats ROM 11:1–21 and EPH 2:1–21 there; the KJV epistle
  subscriptions appended by the Portuguese and Thai editions are stripped. Details: `data/bible/README.md`.
- **Labels.** None. Per-language metadata carried alongside: translation, year, license, translation style
  (literal / meaning-based / mixed, with a confidence), source.
- **Sensitive content.** Religious text, including descriptions of violence, slavery and punishment, and
  historical views on gender and ethnicity. Personal names are biblical figures; no data about living people.
- **Known gaps and quirks.** 13 sample translations are NT-only, so the whole arm is NT-only. Some project codes
  differ from the text's actual variety (`quy` text is South Bolivian Quechua `quh`, `gug` is Eastern Bolivian
  Guarani `gui`, `ipk` is Northwest Alaska Iñupiatun `esk`, `jav` is Caribbean Javanese `jvn`; `azj` is filed by
  eBible as `azb` but is Latin-script North Azerbaijani). Burmese text had U+200B between syllables (stripped by
  normalization). Word-level statistics are not meaningful for languages written without spaces (cmn, jpn, tha, mya).
  Translations differ in style and in source (some are translated from English, some from Greek), which is a
  covariate, not a control.

## Collection process

- **Sources** (pinned): 43 texts from the BibleNLP eBible corpus (github.com/BibleNLP/ebible, commit `2bde52b`,
  catalogue of July 2024); 7 (Greek, Finnish, Korean, Malagasy, Māori, Amharic, Zulu) from Christodoulopoulos &
  Steedman (2015), github.com/christos-c/bible-corpus. ebible.org itself was not reachable from the build
  environment.
- **Selection rule** (fixed before training): open license first, then full Bible over NT-only, then
  meaning-based over literal style. Reserve languages and reasons for every swap are logged in `selection.csv`
  and `prereg/DEVIATIONS.md`.
- **Alignment.** A unit is kept only if every language has text for every verse in it. Text without merge markers
  (bible-corpus) reads a gap of up to four verses after a verse with text as a merge, except verses that critical
  editions omit. English (KJV) numbering in 2 Corinthians 13 and 3 John is remapped. Details: `data/bible/README.md`.

## Preprocessing

Unicode NFC; zero-width space, BOM, LRM and RLM removed; whitespace runs collapsed; no lowercasing, no
tokenization, no filtering of content. The build writes the SHA-256 of every split file to
`data/processed/bible/split_manifest.json`; the registered build is committed as `data/bible/split_manifest.json`,
so a rebuild can be checked byte for byte (`diff` the two files). BPE tokenizers are trained on each language's train split only.

## Uses

- **Intended:** controlled cross-lingual comparison of language-model learning (the study's RQ1–RQ4), tokenizer
  studies, and as the base text for the counterfactual variants.
- **Not intended:** training general-purpose or deployed models; drawing conclusions about the speakers of a
  language; religious or theological analysis. Results describe models, not languages.
- **Risks.** One translated religious domain: vocabulary, register and translationese differ from everyday
  language, so absolute numbers do not transfer to other text.

## Distribution

- **Text: not redistributed.** Users rebuild it from the pinned sources; each translation keeps its own license.
- **Weights and tokenizers** (possibly derived from the text): releasable for the 36 languages whose text is public
  domain, CC BY or CC BY-SA, and for the script controls of those languages (the BPE runs of the two controls
  finished before their weights export was enabled, so only their metrics exist unless retrained); CC BY-SA text gives CC BY-SA 4.0
  weights, the rest CC BY 4.0. 13 languages under ND or NC terms (urd tur azj tha jav amh aii som quy gug tpi quc
  ipk) are metrics only; `zul` waits for its edition and license to be identified. `fin` (public domain) and `kor`
  (rights expired 2011, credit line required) are overrides to confirm before camera-ready.
- **Metrics** (learning curves, per-unit bits, standard verse references only): CC BY 4.0, every run.
- **Credit:** each translation, its copyright holder and license (paper appendix, from `bible_licenses.csv`);
  eBible.org and BibleNLP; Christodoulopoulos & Steedman (2015).

## Maintenance

Maintained by the study author in this repository. Changes to the selection or the splits after the
pre-registration freeze are logged in `prereg/DEVIATIONS.md`; the license audit is re-run by
`scripts/release/audit_licenses.py` whenever `selection.csv` changes.
