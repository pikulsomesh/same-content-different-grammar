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
| `extras.csv` | Extra controlled variants outside the 50 (now: `uig-latn`, `arb-latn`), aligned to the same units and splits |
| `extra_translations.csv` | Second translations of 8 sample languages for gate G3 (codes `<lang>__<translation id>`, arm `bible-xt`), aligned to the same units and splits |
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
- **Duplicated chapters.** A chapter in which at least half of the verses (and at least 3) have
  text identical to verses of one other chapter is a copy; its units are dropped in every
  language (when two chapters match each other, the one with the larger share, or the later
  one, is the copy). The Zulu source repeats ROM 11:1–21 as ROM 12 and EPH 2:1–21 as EPH 3, so
  ROM 12 (18 units, train) and EPH 3 (12 units, test) are dropped. `align_report.json` lists them
  under `duplicate_chapters` and `duplicate_chapter_dropped_units`.
  Result: **6,823 units covering 7,827 of 7,957 NT verses**; 803 units span 2+ verses.
- **Split.** Whole books: test 673 units (9.9%), dev 259 (3.8%), train 5,891. Mark (the
  hyperparameter-tuning book) is in train. Changing either book list needs an entry in
  `prereg/DEVIATIONS.md`.
- Text is NFC-normalized with whitespace collapsed and invisible layout marks removed. Portuguese
  and Thai (both KJV-tradition editions) append the KJV epistle subscriptions ("Escrita de Roma…",
  "[เขียนถึง…]") to the last verse of Romans–Hebrews; these are cut (`strip_subscriptions`; 13
  verses each, listed under `subscriptions_stripped` in `align_report.json`). Nothing else is changed.

Training sizes range from 0.65 MB (Mandarin) to 2.84 MB (Burmese) of UTF-8, which is the byte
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
- **Extra variant `arb-latn` (built by default; secondary script pair):** the Arabic text (`arb`)
  romanized by `scdg.arabic_translit`, written to `data/processed/bible/arb-latn/` with the same
  unit ids and splits. `source` is `derived`: nothing is downloaded, the transform runs on the
  fetched Arabic verses, and every verse is checked to convert back exactly. See
  [Arabic romanization](#arabic-romanization-arb-latn) below.
- **Other same-text script controls (not built):** Urdu Geo Version exists in Perso-Arabic (chosen),
  Devanagari (`urdgvh`) and Latin; Uyghur Mukeddes Kalam in Arabic (chosen), Latin and Cyrillic.
  eBible's `urd-urd` is Urdu in Devanagari and must not be used as "Urdu".

## Second translations for gate G3 (`extra_translations.csv`)

G3 compares the variance between two translations of one language with the variance between
languages (`prereg/PREREGISTRATION.md` §6). Eight sample languages get a second eBible translation.
`prepare_bible.py all` builds them by default next to the main sample, into
`data/processed/bible/<lang>__<translation id>/`, with the same unit ids and the same
train/dev/test books as every other language.

| Language | Main pick (style) | Second translation (style, year) | License |
| --- | --- | --- | --- |
| English | engfbv (meaning-based) | `engwebp` World English Bible (formal, 2000) | Public domain |
| Spanish | spapddpt (meaning-based) | `spaRV1909` Reina–Valera 1909 (formal) | Public domain |
| Hindi | hincv (meaning-based) | `hin2017` Indian Revised Version (formal, 2019) | CC BY-SA 4.0 |
| Tamil | tamtcv (meaning-based) | `tam2017` Indian Revised Version (formal, 2019) | CC BY-SA 4.0 |
| Vietnamese | vieovcb (meaning-based) | `vie1934` Kinh Thánh, Cadman (formal, 1934) | Public domain |
| Swahili | swhonen (meaning-based) | `swhulb` Unlocked Literal Bible (literal, 2019) | CC BY-SA 4.0 |
| Mandarin | cmn-cu89s (formal) | `cmnfeb` Free Easy-to-read Bible (meaning-based, 2022) | CC BY-SA 4.0 |
| Indonesian | ind (meaning-based) | `indags` Alkitab Gratis untuk Semua (meaning-based, 2023) | CC BY-SA 4.0 |

**Selection rule (fixed before any Bible-arm result).** Eligible: a different eBible translation of a
sample language in the pinned snapshot, not a script or spelling variant of the main pick, under an
open license (public domain, CC BY or CC BY-SA, so weights can be released), and filling **every** one
of the 6,853 units. The last condition keeps the verse intersection identical with or without the
extras, which is what the registration's "computed once, over all chosen and extra translations"
requires; `prepare_bible.py` refuses an extra that misses a unit. Among eligible texts, the 8 spread
families (6 of the sample's families; 3 Indo-European) and scripts (Latin, Devanagari, Tamil, Han),
and most differ in style from the main pick, so the check is not made easy by near-duplicate texts.

Excluded: Arabic Van Dyck (`arb-vd`, not in the corpus snapshot); Persian `pesOPV` (misses 5 units),
French `francl` (4), Malayalam `mal2015` (1) and K'iche' `quctt` (1, in Jude); ND or NC texts.
Eligible reserves, used only if a pick turns out invalid before training: `deu1912`, `hat`
(Bib La), `myajvb` (Judson), `benirv`, `porbrbsl`, `hauulb`.

Caveats: `cmnfeb` and `indags` are translated from the English Free Bible Version, which is also the
English main pick, and `swhulb` from the English Unlocked Literal Bible; each is still an
independent text in its language. `engwebp`'s year is the WEB's completion; eBible's file is a
later update.

Runs: arm `bible-xt`, langs `eng__engwebp,spa__spaRV1909,hin__hin2017,tam__tam2017,vie__vie1934,swh__swhulb,cmn__cmnfeb,ind__indags`
(or `@data/bible/extra_translations.csv:lang`), tokenizer `bpe` (tokenizer A), seeds 0,1,2: 24 runs.

## Arabic romanization (`arb-latn`)

The control has to change the script and nothing else, so the romanization must be **lossless**:
the Latin text holds exactly the information of the Arabic text. Standard romanizations are not:
DIN 31635 and ALA-LC write all hamza seats as one ʾ, drop sukun, write shadda as a doubled letter
(ambiguous next to a real double consonant, as in مددت *madadtu*) and render tanwin like a
vowel plus n. On this edition (fully vowelled) a DIN-style letter-by-letter scheme merges 73 distinct Arabic word types
and 7 verses. Buckwalter is lossless but uses ASCII symbols ($ * < > | } ~ `) as letters, which
the BPE pre-tokenizer would cut out of words, so it would also change tokenization.

The scheme (`scdg-arabic-latin-v1`) therefore maps each Arabic code point to exactly one Latin
code point:

- consonants take DIN 31635 / ISO 233 values (b t ṯ ǧ ḥ ḫ d ḏ r z s š ṣ ḍ ṭ ẓ ʿ ġ f q k l m n h w y),
  ta marbuta ẗ and alif maqsura ỳ (ISO 233), alif ā;
- hamza ʾ, with its seats each a distinct letter: أ â, إ ạ, آ ã, ؤ ŵ, ئ ŷ; alif wasla ȧ;
- vowel marks as written: fatha a, damma u, kasra i, tanwin á ú í, sukun ᵒ, shadda ː (in the
  order the text stores them; Unicode NFC puts the vowel before shadda), dagger alif ᵃ;
- ، ؛ ؟ become , ; ? and Arabic-Indic digits become ASCII digits.

Every output character is a single NFC-stable Unicode letter, so the pre-tokenizer splits the
romanized text into exactly the same pieces as the Arabic (126,415 pre-tokens in train for both).
`romanize` refuses input that already contains an output character or an unmapped Arabic
character, so `deromanize(romanize(x)) == x` holds for every accepted input. Example (GAL 1:1):
مِنْ بُولُسَ، وَهُوَ رَسُولٌ → *minᵒ buwlusa, wahuwa rasuwlú*.

On the processed corpus all 6,823 units convert back byte for byte and no two word types merge
(`python -m scdg.arabic_translit check data/processed/bible/arb data/processed/bible/arb-latn`).
Character counts and whitespace words are identical; UTF-8 size falls from 1.67 to 1.20 MB in
train (Arabic letters take 2 bytes, most Latin ones 1), so compare the pair in bits per verse,
not per byte or token. The choice of scheme is marked open in the paper.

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

`verse_meta.csv`: proper-noun and divine-name density per held-out test verse (English text), for the exploratory
per-verse difficulty analysis. Built once after the `prereg-v1` tag with
`python -m scdg.analysis verse-meta --out data/bible/verse_meta.csv` (it reads the test books, so not before the tag).
