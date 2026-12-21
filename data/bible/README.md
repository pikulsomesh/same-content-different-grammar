# Bible arm data

Builds the content-identical New Testament (NT) corpus for the 50-language Bible arm.

```bash
python data/bible/prepare_bible.py all          # fetch, align, split (stdlib only; ~1 min plus downloads)
```

Output, for every language code `<lang>` in `selection.csv` (column `lang`):

```
data/processed/bible/<lang>/{train,dev,test}.txt        # one alignment unit per line
data/processed/bible/<lang>/{train,dev,test}_ids.txt    # unit ids, identical for every language
data/processed/bible/units.tsv                          # unit id, book, verses in the unit
data/processed/bible/align_report.json                  # kept/dropped units, sizes per language
data/processed/bible/split_manifest.json                # SHA-256 of every split file
```

## Files here

| File | What it is |
| --- | --- |
| `selection.csv` | One translation per language: source, file, license, translation style (covariate), status, notes |
| `prepare_bible.py` | `fetch` / `align` / `split` / `all` |
| `test_books.txt` | Test books (registered in `prereg/PREREGISTRATION.md`): GAL EPH PHP COL 1TH 2TH JAS 1PE |
| `extras.csv` | Extra controlled variants outside the 50 (now: `uig-latn`), aligned to the same units and splits |
| `dev_books.txt` | Dev books for RQ4 feature selection only: 1TI 2TI TIT 2PE JUD |

`lang` is the project's language code (it matches `typology/` and `data/eval/`). `text_iso639_3` is
the code of the actual text where the two differ: Southern Quechua is South Bolivian Quechua
(`quh`), Guarani is Eastern Bolivian Guarani (`gui`), Iñupiaq is Northwest Alaska Iñupiatun
(`esk`), Azerbaijani is filed by eBible as `azb` but is Latin-script North Azerbaijani, and
Javanese is Caribbean (Suriname) Javanese (`jvn`).

## Sources (pinned commits)

- **eBible corpus** (BibleNLP; 43 languages), https://github.com/BibleNLP/ebible. Each
  translation keeps its own license.
- **Christodoulopoulos & Steedman (2015)**, "A massively parallel corpus: the Bible in 100
  languages", *Language Resources and Evaluation* 49(2); https://github.com/christos-c/bible-corpus
  (CC0 markup). Used for 7 languages eBible lacks: Greek, Finnish, Korean, Malagasy, Māori, Amharic
  and Zulu (Amharic is in eBible's catalogue but missing from its corpus files).

ebible.org itself is not reachable from the build environment, so availability reflects the
BibleNLP snapshot (catalogue dated July 2024).

## How alignment works

- **Scope.** 13 picks are NT-only, so the whole arm is NT-only (rule: if any language lacks the
  Old Testament, use the NT for all). Deuterocanonical books are never used.
- **Units.** A unit is one verse, or consecutive verses merged when *any* translation combines
  them (eBible `<range>`), plus four fixed groups where versification traditions differ
  (ACT 19:40–41, 2CO 13:12–13, 3JN 1:14–15, REV 12:18–13:1).
- **bible-corpus texts** have no merge marker: a gap of up to 4 verses right after a verse with
  text is read as a merge, except for verses that critical editions omit (e.g. MAT 17:21, the
  longer ending of Mark, JHN 7:53–8:11), which stay missing. English (KJV) verse numbers in
  2 Corinthians 13 and 3 John are remapped to the original versification.
- **Intersection.** A unit is kept only if every language has text for every verse in it.
  Result: **6,853 units covering 7,869 of 7,957 NT verses**; 813 units span 2+ verses.
- **Split.** Whole books: test 685 units (10.0%), dev 259 (3.8%), train 5,909. Mark (the
  hyperparameter-tuning book) is in train. Changing either book list needs an entry in
  `prereg/DEVIATIONS.md`.
- Text is NFC-normalized with whitespace collapsed; nothing else is changed.

Training sizes range from 0.66 MB (Mandarin) to 3.7 MB (Burmese) of UTF-8, which is the byte
premium the analysis models as a covariate.

## Selection rules and known weaknesses

Preference order: modern, meaning-based, translated independently (not from an English Bible),
openly licensed, complete NT. Translation style is recorded as a covariate: 30 meaning-based, 18
formal, 2 literal. Style labels marked `low` confidence are best guesses from titles and
publishers and should be checked by a speaker.

- **Swaps (decided Dec 20, 2026).** No usable open text exists for Welsh, Kazakh, Mongolian,
  Georgian, Khmer, Maltese, Basque (only Leizarraga 1571) or Armenian (Gospels only). They are
  replaced by K'iche', Esperanto, Tok Pisin, Dholuo, Iñupiaq, Igbo, Assyrian Neo-Aramaic and
  Azerbaijani. Lost: the Arabic–Maltese and Vietnamese–Khmer pairs, and the Kartvelian, Mongolic
  and Basque families. Gained: Turkish–Azerbaijani (near-identical grammar), Haitian Creole–Tok
  Pisin (French- vs English-lexifier creoles), three Semitic languages in three scripts, and four
  new families (Mayan, Nilo-Saharan, Eskimo-Aleut, constructed). Indo-European stays at 15 when
  Glottolog's classification of the two creoles is counted.
- **High risk (status `high-risk`):** Greek is the 1850 Vamvas text (unaccented, archaic
  register); Korean is the 1961 Revised Version; Malagasy and Māori are 19th-century; Zulu's
  edition is unidentified; Javanese is the Suriname variety; Guarani is Bolivian, not Paraguayan.
- **Translated from English:** Thai (Thai KJV). Translations derived from the English Free Bible
  Version (Portuguese `porblt`, Mandarin `cmnfeb`) or WEB (French `frasbl`) were avoided.
- **Extra variant `uig-latn` (built by default):** the same Uyghur translation as `uig`, in
  Latin script, written to `data/processed/bible/uig-latn/` with the same unit ids and splits.
  It is a clean script-only pair standing in for the lost Arabic–Maltese pair. Extras never change
  the units of the 50 and are listed under `extras` (not `languages`) in `split_manifest.json`
  and `align_report.json`. Where the Latin file leaves a merge unmarked (one verse, PHP 2:3), the
  Arabic twin's merge is used (`same_text_as`).
- **Other same-text script controls (not built):** Urdu Geo Version exists in Perso-Arabic (chosen),
  Devanagari (`urdgvh`) and Latin; Uyghur Mukeddes Kalam in Arabic (chosen), Latin and Cyrillic.
  eBible's `urd-urd` is Urdu in Devanagari and must not be used as "Urdu".

## Licenses

22 CC BY-SA, 3 CC BY, 9 public domain, 1 CC BY-ND (Turkish), 11 CC BY-NC-ND (Urdu,
Azerbaijani, Thai, Javanese, Assyrian, Somali, Quechua, Guarani, Tok Pisin, K'iche', Iñupiaq; none
has an open alternative in eBible), and 4 to verify (Finnish 1933/38, Korean 1961, Amharic 1962,
Zulu). Processed text is never committed or redistributed; only scripts and this metadata are.
Whether model weights trained on ND/NC texts may be released is for the release audit to decide.

## Corpus covariates

`covariates.csv` holds per-language statistics of the processed corpus for the analysis:
byte premium against English on our own aligned verses, bytes/characters per verse, tokens
per verse under the byte tokenizer and under a BPE tokenizer trained as the trainer trains it,
word vocabulary size, TTR and MATTR, character inventory, share of invisible format
characters, and the translation style from `selection.csv`. Column definitions are in
`src/scdg/corpus_stats.py`. Rebuild after any change to the data or the selection:

```bash
python data/bible/prepare_bible.py all --out data/processed/bible
python scripts/corpus_stats.py --jobs 4      # ~20 s on 4 cores
```

Caveats: word columns are meaningless where `space_segmented` is 0 (Chinese, Japanese, Thai,
Burmese). The CSV is built after PR 28, which strips U+200B/U+FEFF/U+200E/U+200F in
normalization; before it, the Burmese edition's syllable-separating U+200B was 22% of its bytes
(byte premium 4.63 instead of 3.62, 96 instead of 39 BPE tokens per verse). `format_byte_share`
should now be non-zero only for ZWNJ/ZWJ (Persian, Assyrian Neo-Aramaic). Tok Pisin's BPE
saturates (3,417 < 4,096) because its whole word vocabulary is ~1,300 types.
