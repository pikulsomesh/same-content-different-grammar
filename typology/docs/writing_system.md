# Writing-system covariates: coding rules

Table: `data/writing_system.csv` (one row per language: the 50-language sample plus the two script controls
`uig-latn` and `arb-latn`). Build:

```bash
python data/bible/prepare_bible.py all     # processed Bible text, ~1 min
python scripts/writing_covariates.py       # ~40 s
```

Why: in this sample script is entangled with typology. 8 of 9 abugida languages are SOV, all abjads are Afro-Asiatic
or Indo-Iranian, and the only unspaced scripts are East and Southeast Asian. A model of bits per verse on word order or
morphology without writing-system covariates attributes script effects to grammar (see `prereg/DEVIATIONS.md`,
2026-12-21, §5 H1/H2).

## Hand-coded columns (`config/writing_system.csv`)

| Column | Rule | Source |
| --- | --- | --- |
| `iso15924` | ISO 15924 code of the script the Bible text is written in | `config/languages.csv` |
| `script_type` | One of alphabet, abjad, abugida, logographic, syllabary, mixed. Same value as `features_coded.csv` (a test enforces this): Arnett, Chang & Bergen (2024) by default, overridden **by orthography** where the language's spelling departs from the script's default (Uyghur Arabic script writes every vowel: alphabet; Korean Hangul: alphabet, written in syllable blocks; Japanese: mixed) | Arnett et al. 2024; Daniels & Bright 1996 (*The World's Writing Systems*); Daniels 1990 for the abjad/abugida terms; linguist review Q19–Q20 |
| `script_type_components` | For `mixed`, the component types (Japanese: logographic+syllabary); otherwise equal to `script_type` | Daniels & Bright 1996 |
| `notes` | Per-language remarks (vowel pointing, word spacing, reviewer splits) | |

Disputed values (already in `config/sensitivity.csv`): Assyrian Neo-Aramaic abjad vs alphabet (Q20). Amharic is
coded abugida; some descriptions call Ethiopic a syllabary because each consonant–vowel symbol is one code point.
No sample language is coded syllabary. The extras: `uig-latn` is alphabet (Uyghur Latin script); `arb-latn` is
alphabet in form, because the lossless romanization writes the vocalized text's short vowels as letters.

## Measured columns (computed on each language's `train.txt`)

Text is the training split after `prepare_bible.py` normalization (NFC; invisible format characters removed except
ZWJ/ZWNJ). Definitions are in `src/scdg/writing_system.py`.

| Column | Definition |
| --- | --- |
| `bytes_per_char` | Mean UTF-8 bytes per code point, all characters except newlines |
| `bytes_per_letter` | The same over letters (L*) and combining marks (M*) only |
| `bytes_per_grapheme` | UTF-8 bytes of letters and marks / number of graphemes |
| `space_rate`, `space_separated` | Spaces per non-space character; `space_separated` = 1 if ≥ 0.06 (same threshold as `space_segmented` in `data/bible/covariates.csv`; the two agree for every language). 0 for Japanese, Mandarin, Thai and Burmese |
| `grapheme_inventory` | Distinct graphemes occurring ≥ 5 times. A grapheme is a letter plus its following combining marks and joiners, case folded: a Devanagari consonant with its vowel sign is one grapheme, a conjunct is two; a vocalized Arabic letter with its harakat is one. **Primary inventory measure** |
| `log2_grapheme_inventory` | log₂ of the above; the form that enters models |
| `grapheme_inventory_90` | Graphemes needed to cover 90% of grapheme tokens (robust to rare names and loans) |
| `letter_inventory` | Distinct letter and mark code points (case folded, NFC, ≥ 5 occurrences) |
| `letter_inventory_nfd` | The same after NFD: Hangul syllables become jamo, accented Latin letters become base + accent. Closest to the alphabet a reader learns |
| `mark_rate` | Combining marks per letter |
| `vowel_pointing` | Abjads only: 1 if `mark_rate` ≥ 0.3 (short vowels written), else 0. Arabic (0.82) and Assyrian Neo-Aramaic (0.50) are pointed; Hebrew, Persian and Urdu are not |

Thresholds (≥ 5 occurrences, 0.06 spaces per character, 0.3 marks per letter) were set before any model results
exist and are constants in `scdg.writing_system`.

## Collinearity (49-language analysis sample)

| | log byte premium | log₂ grapheme inventory | space separated | bytes per char |
| --- | --- | --- | --- | --- |
| log byte premium | 1 | 0.58 | −0.21 | 0.71 |
| log₂ grapheme inventory | | 1 | −0.59 | 0.92 |
| space separated | | | 1 | −0.56 |

`bytes_per_char` is nearly a function of the inventory (r = 0.92) and should not enter a model with it. Variance
inflation: log byte premium + script type + space separated, max VIF 3.7; adding log₂ grapheme inventory raises the
maximum to 5.5 (abugida); the continuous block log byte premium + log₂ grapheme inventory + space separated has max
VIF 2.3 with 3 instead of 6 degrees of freedom.

## Values worth knowing

| Language | Inventory | Bytes/char | Note |
| --- | --- | --- | --- |
| Māori | 14 | 1.00 | smallest inventory |
| Russian, Greek, Hebrew, Uyghur | 24–34 | 1.8–1.9 | small inventory, 2-byte scripts |
| Indic abugidas | 201–480 | 2.6–2.8 | consonant + vowel-sign combinations |
| Burmese | 654 | 2.90 | highest marks per letter (1.25); unspaced |
| Korean | 736 (63 jamo) | 2.51 | syllable blocks |
| Japanese, Mandarin | 1,132, 1,500 | 3.0 | unspaced |
| Arabic (vocalized) | 302 (44 letters) | 1.88 | letter × haraka combinations |
