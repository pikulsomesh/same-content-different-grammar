"""Writing-system covariates per language, measured on the processed Bible text.

The H1 model compares languages on bits per verse. Part of what differs between
languages is the writing system, not the grammar: how many symbols the script
has, how many bytes each takes, and whether words are delimited. Without these
covariates script is confounded with typology (every abugida in the sample is
South or Southeast Asian or Ethiopian, every abjad Afro-Asiatic or Indo-Iranian).
Coding rules are in ``typology/docs/writing_system.md``.

Measured on ``<root>/<lang>/train.txt`` (the text the models see), after the
normalization in ``prepare_bible.py`` (NFC, invisible format characters other
than ZWJ/ZWNJ removed). Columns:

* ``bytes_per_char``: mean UTF-8 bytes per Unicode code point over all
  characters except newlines (spaces and punctuation included). This is what
  the byte tokenizer sees per character.
* ``bytes_per_letter``: the same over letters and combining marks only.
* ``bytes_per_grapheme``: UTF-8 bytes of letters and marks / number of
  graphemes (see below). The cost of one written symbol.
* ``space_rate``: spaces per non-space character.
* ``space_separated``: 1 if ``space_rate >= SPACE_SEPARATED_MIN`` (words
  delimited by spaces), else 0. Same threshold as ``space_segmented`` in
  ``data/bible/covariates.csv``.
* ``grapheme_inventory``: number of distinct graphemes that occur at least
  ``MIN_COUNT`` times. A grapheme is one letter (Unicode category L*) together
  with the combining marks (M*) and joiners (ZWJ/ZWNJ) that follow it, case
  folded. A Devanagari consonant with its vowel sign is one grapheme; a conjunct
  (consonant + virama + consonant) is two. A fully vocalized Arabic letter with
  its harakat is one grapheme. **Primary inventory covariate.**
* ``letter_inventory``: distinct letter and mark code points (case folded,
  NFC, ``>= MIN_COUNT``): the script's symbol set as encoded.
* ``letter_inventory_nfd``: the same after canonical decomposition (NFD):
  Hangul syllables become jamo and precomposed accented Latin letters become
  base letter + accent. The closest measure of the "alphabet" a reader learns.
* ``grapheme_inventory_90``: graphemes needed to cover 90% of grapheme tokens.
  Less sensitive to rare names and loan spellings than the full inventory.
* ``mark_rate``: combining marks per letter. ``vowel_pointing``: 1 if an abjad
  text writes short vowels (``mark_rate >= VOWEL_POINTING_MIN``), 0 if not,
  empty for other script types. The Arabic Bible here is fully vocalized; the
  Hebrew one is not.
"""

from __future__ import annotations

import math
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable, Sequence

# A grapheme must occur this many times in the training text to count toward an inventory.
MIN_COUNT = 5
# Same threshold as scdg.corpus_stats.SPACE_SEGMENTED_MIN.
SPACE_SEPARATED_MIN = 0.06
# Combining marks per letter at or above which an abjad text counts as vowel-pointed.
VOWEL_POINTING_MIN = 0.3
JOINERS = {"\u200c", "\u200d"}


def is_letter(ch: str) -> bool:
    return unicodedata.category(ch)[0] == "L"


def is_mark(ch: str) -> bool:
    return unicodedata.category(ch)[0] == "M"


def graphemes(text: str) -> list[str]:
    """Split text into graphemes: a letter plus its following marks and joiners.

    Non-letters are dropped. A mark with no preceding letter (rare; e.g. after
    punctuation) is ignored.
    """
    out: list[str] = []
    cur = ""
    for ch in text:
        if is_letter(ch):
            if cur:
                out.append(cur)
            cur = ch
        elif cur and (is_mark(ch) or ch in JOINERS):
            cur += ch
        else:
            if cur:
                out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return [unicodedata.normalize("NFC", g.casefold()) for g in out]


def _inventory(counts: Counter, min_count: int) -> int:
    return sum(1 for c in counts.values() if c >= min_count)


def _coverage_size(counts: Counter, share: float) -> int:
    total = sum(counts.values())
    if not total:
        return 0
    acc = 0
    for n, (_, c) in enumerate(counts.most_common(), 1):
        acc += c
        if acc >= share * total:
            return n
    return len(counts)


def writing_stats(verses: Sequence[str], min_count: int = MIN_COUNT) -> dict:
    text = "\n".join(verses)
    chars = [c for c in text if c != "\n"]
    n_chars = len(chars)
    n_bytes = sum(len(c.encode("utf-8")) for c in chars)
    spaces = sum(1 for c in chars if c.isspace())
    letters = [c for c in chars if is_letter(c) or is_mark(c)]
    n_letters = sum(1 for c in letters if is_letter(c))
    n_marks = len(letters) - n_letters
    letter_bytes = sum(len(c.encode("utf-8")) for c in letters)
    g = Counter(graphemes(text))
    n_g = sum(g.values())
    cp = Counter(c for c in unicodedata.normalize("NFC", text.casefold()) if is_letter(c) or is_mark(c))
    cp_nfd = Counter(c for c in unicodedata.normalize("NFD", text.casefold()) if is_letter(c) or is_mark(c))
    nan = float("nan")
    return {
        "n_chars": n_chars,
        "bytes_per_char": n_bytes / n_chars if n_chars else nan,
        "bytes_per_letter": letter_bytes / len(letters) if letters else nan,
        "bytes_per_grapheme": letter_bytes / n_g if n_g else nan,
        "space_rate": spaces / (n_chars - spaces) if n_chars > spaces else nan,
        "grapheme_inventory": _inventory(g, min_count),
        "grapheme_inventory_90": _coverage_size(g, 0.9),
        "letter_inventory": _inventory(cp, min_count),
        "letter_inventory_nfd": _inventory(cp_nfd, min_count),
        "mark_rate": n_marks / n_letters if n_letters else nan,
    }


def language_row(train: Iterable[str], script_type: str, min_count: int = MIN_COUNT) -> dict:
    verses = [v for v in train if v.strip()]
    row = writing_stats(verses, min_count)
    row["space_separated"] = int(row["space_rate"] >= SPACE_SEPARATED_MIN)
    row["log2_grapheme_inventory"] = math.log2(row["grapheme_inventory"]) if row["grapheme_inventory"] else float("nan")
    if script_type == "abjad":
        row["vowel_pointing"] = int(row["mark_rate"] >= VOWEL_POINTING_MIN)
    else:
        row["vowel_pointing"] = ""
    return row


def read_train(root: Path, lang: str) -> list[str]:
    return Path(root / lang / "train.txt").read_text(encoding="utf-8").split("\n")
