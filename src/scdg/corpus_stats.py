"""Per-language corpus statistics used as covariates in the analysis.

All statistics are computed on the project's own processed Bible data
(``data/processed/bible``, built by ``data/bible/prepare_bible.py``), not on
published tables, so every language is measured on the same verses.

Two inputs are read:

* ``<root>/aligned/<lang>.txt``: every aligned unit, line i = the same verse
  range in every language. Used for the byte premium (needs parallel lines).
* ``<root>/<lang>/train.txt``: the training split the models see. Used for
  length, tokenizer and vocabulary statistics.

Columns (one row per language):

* ``byte_premium``: sum of UTF-8 bytes in the language / sum in English over
  aligned units where both are non-empty (Arnett, Chang & Bergen 2024 define
  the premium as this ratio on parallel text). ``byte_premium_ols`` is the
  through-origin slope of language bytes on English bytes per unit, and
  ``char_premium`` the same ratio in Unicode code points.
* ``bytes_per_verse``, ``chars_per_verse``: means over training units
  (one unit = one line; a few units are merged verse ranges).
  ``format_byte_share`` = share of bytes that are invisible Unicode format
  characters (category Cf). A check on normalization: the Burmese edition puts
  U+200B between syllables (22% of its bytes), which prepare_bible.py strips
  since PR 28; ZWNJ/ZWJ are kept because Persian and Aramaic spell with them.
* ``byte_tokens_per_verse``: tokens per unit under the byte tokenizer (equal
  to bytes; EOS separators are not counted).
* ``bpe_tokens_per_verse``, ``bpe_bytes_per_token``: under a BPE tokenizer
  trained exactly as the trainer trains it (``scdg.tokenizers``, training split
  only, ``--vocab-size`` default 4,096). ``bpe_vocab_used`` = distinct BPE ids
  that occur in the training split.
* ``words_per_verse``, ``word_types``, ``ttr``, ``mattr``, ``hapax_ratio``:
  word-level statistics. A word is a maximal run of letters and combining
  marks (the same letter class as the BPE pre-tokenizer), lowercased with
  Unicode case folding; an apostrophe after a letter stays in the word (K'iche'
  writes the glottal stop with ASCII '). ``ttr`` is types / tokens over the whole training
  split and depends on its length; ``mattr`` is the moving-average TTR
  (Covington & McFall 2010) over windows of ``--mattr-window`` words, which
  does not. ``hapax_ratio`` = share of types seen once.
  For scripts written without spaces between words (Chinese, Japanese, Thai,
  ...), letter runs are phrases or clauses, not words; ``space_segmented`` is
  0 for those languages and their word columns should not enter a model
  without this flag. ``char_types`` (distinct code points) and
  ``char_ttr_mattr`` (MATTR over characters) are given for every language.
* ``translation_style``, ``style_confidence``, ``translation_id``,
  ``translation_year``: copied from ``data/bible/selection.csv``.
"""

from __future__ import annotations

import csv
import math
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Iterable, Sequence


# Spaces per non-space character below this means words are not space-delimited.
# English ~0.2, Turkish ~0.15, the least spaced alphabetic language here is > 0.08;
# Chinese and Japanese are ~0.00x, Thai uses spaces only between phrases (~0.03).
SPACE_SEGMENTED_MIN = 0.06


def read_lines(path: Path) -> list[str]:
    text = Path(path).read_text(encoding="utf-8")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def byte_premium(lang: Sequence[str], ref: Sequence[str]) -> dict:
    """Byte and character premium of ``lang`` relative to ``ref`` over parallel lines."""
    if len(lang) != len(ref):
        raise ValueError(f"line counts differ: {len(lang)} vs {len(ref)}")
    bl = br = cl = cr = n = 0
    sxy = sxx = 0.0
    for a, b in zip(lang, ref):
        a, b = a.strip(), b.strip()
        if not a or not b:
            continue
        y, x = len(a.encode("utf-8")), len(b.encode("utf-8"))
        bl += y
        br += x
        cl += len(a)
        cr += len(b)
        sxy += x * y
        sxx += x * x
        n += 1
    if n == 0:
        raise ValueError("no shared non-empty lines")
    return {
        "n_aligned": n,
        "byte_premium": bl / br,
        "byte_premium_ols": sxy / sxx,
        "char_premium": cl / cr,
    }


# Apostrophe-like characters continue a word once it has started: K'iche' writes the glottal
# stop with ASCII ' (b'i', wa'), Assyrian/Polynesian/Hawaiian-style orthographies use U+02BC or
# U+2019, and English contractions stay one word.
APOSTROPHES = {"'", "\u2019", "\u02bc"}


def words(text: str) -> list[str]:
    """Maximal runs of letters and combining marks (Unicode L* and M*), case-folded.

    An apostrophe-like character after a letter stays in the word (see ``APOSTROPHES``).
    """
    out: list[str] = []
    cur: list[str] = []
    for ch in unicodedata.normalize("NFC", text):
        if unicodedata.category(ch)[0] in "LM" or (cur and ch in APOSTROPHES):
            cur.append(ch)
        elif cur:
            out.append("".join(cur).casefold())
            cur = []
    if cur:
        out.append("".join(cur).casefold())
    return out


def mattr(tokens: Sequence[str], window: int) -> float:
    """Moving-average type-token ratio; plain TTR when there are fewer tokens than ``window``."""
    n = len(tokens)
    if n == 0:
        return float("nan")
    if n <= window:
        return len(set(tokens)) / n
    counts: Counter = Counter(tokens[:window])
    total = len(counts)
    for i in range(window, n):
        new, old = tokens[i], tokens[i - window]
        counts[new] += 1
        counts[old] -= 1
        if counts[old] == 0:
            del counts[old]
        total += len(counts)
    return total / (window * (n - window + 1))


def length_stats(verses: Sequence[str]) -> dict:
    n = len(verses)
    nbytes = sum(len(v.encode("utf-8")) for v in verses)
    nchars = sum(len(v) for v in verses)
    spaces = sum(v.count(" ") for v in verses)
    cf_bytes = sum(len(c.encode("utf-8")) for v in verses for c in v if unicodedata.category(c) == "Cf")
    return {
        "n_train_verses": n,
        "train_bytes": nbytes,
        "bytes_per_verse": nbytes / n,
        "chars_per_verse": nchars / n,
        "bytes_per_char": nbytes / nchars,
        "byte_tokens_per_verse": nbytes / n,
        "spaces_per_char": spaces / max(nchars - spaces, 1),
        "format_byte_share": cf_bytes / nbytes,
    }


def word_stats(verses: Sequence[str], window: int) -> dict:
    toks: list[str] = []
    for v in verses:
        toks.extend(words(v))
    counts = Counter(toks)
    chars = [c for v in verses for c in unicodedata.normalize("NFC", v) if not c.isspace()]
    return {
        "words_per_verse": len(toks) / len(verses),
        "word_types": len(counts),
        "ttr": len(counts) / len(toks) if toks else float("nan"),
        "mattr": mattr(toks, window),
        "hapax_ratio": sum(1 for c in counts.values() if c == 1) / len(counts) if counts else float("nan"),
        "char_types": len(set(chars)),
        "char_mattr": mattr(chars, window),
    }


def bpe_stats(verses: Sequence[str], vocab_size: int) -> dict:
    from .tokenizers import BPETokenizer

    tok = BPETokenizer.train(verses, vocab_size=vocab_size)
    ids = tok.encode_batch(list(verses))
    ntok = sum(len(x) for x in ids)
    nbytes = sum(len(v.encode("utf-8")) for v in verses)
    return {
        "bpe_vocab_size": tok.vocab_size,
        "bpe_tokens_per_verse": ntok / len(verses),
        "bpe_bytes_per_token": nbytes / ntok,
        "bpe_vocab_used": len({i for x in ids for i in x}),
    }


def read_selection(path: Path) -> dict[str, dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return {r["lang"]: r for r in csv.DictReader(f)}


def language_row(root: Path, lang: str, ref_aligned: list[str], sel: dict | None,
                 vocab_size: int, window: int, bpe: bool = True) -> dict:
    row: dict = {"lang": lang}
    row.update(byte_premium(read_lines(root / "aligned" / f"{lang}.txt"), ref_aligned))
    train = [v for v in read_lines(root / lang / "train.txt") if v.strip()]
    row.update(length_stats(train))
    row["space_segmented"] = int(row["spaces_per_char"] >= SPACE_SEGMENTED_MIN)
    if bpe:
        row.update(bpe_stats(train, vocab_size))
    row.update(word_stats(train, window))
    sel = sel or {}
    row["translation_style"] = sel.get("style", "")
    row["style_confidence"] = sel.get("style_confidence", "")
    row["translation_id"] = sel.get("translation_id", "")
    row["selection_status"] = sel.get("status", "")
    row["translation_year"] = sel.get("year", "")
    return row


def _fmt(v):
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        return f"{v:.6g}" if abs(v) < 1e6 else f"{v:.0f}"
    return v


def write_csv(rows: Iterable[dict], out: Path) -> None:
    rows = list(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: _fmt(v) for k, v in r.items()})
