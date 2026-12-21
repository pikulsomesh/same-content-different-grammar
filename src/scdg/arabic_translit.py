"""Lossless romanization of Arabic script, for the Arabic vs romanized-Arabic script control.

The control asks one question: does the writing system alone change how well a small model
learns the same text? So the romanized corpus must carry exactly the information of the Arabic
one, no more and no less. This module therefore maps **every Arabic code point to exactly one
Latin code point**, and :func:`deromanize` inverts it character by character:

* Letters take DIN 31635 / ISO 233 consonant values (b t ṯ ǧ ḥ ḫ d ḏ r z s š ṣ ḍ ṭ ẓ ʿ ġ f q k l
  m n h w y), with ISO 233's ẗ for tāʾ marbūṭa and ỳ for alif maqṣūra, and ā for alif.
* Where those standards write one Latin symbol for several Arabic characters, or a pair of
  symbols for one, we pick a distinct single letter instead, so nothing merges:
  hamza ء ʾ, and its seats أ â, إ ạ, آ ã, ؤ ŵ, ئ ŷ (circumflex = hamza on a carrier, dot below =
  hamza below, tilde = madda); alif waṣla ٱ ȧ.
* Short-vowel marks are written as the vowel (fatha a, damma u, kasra i), tanwīn as the
  accented vowel (á ú í), sukūn as ᵒ and shadda as ː (a length mark), in the order the source
  stores them. Shadda is *not* written as a doubled consonant, because a doubled consonant also
  occurs without shadda (مددت), which would make the mapping ambiguous.
* Arabic punctuation becomes its Latin counterpart (، , ؛ ; ؟ ?) and Arabic-Indic digits become
  ASCII digits. Everything else (space, . : ! « » brackets) passes through unchanged.

Every output character is a Unicode letter (category L), so the BPE pre-tokenizer
(:data:`scdg.tokenizers.PRETOKENIZE_PATTERN`) keeps a romanized word in one piece exactly as it
keeps the Arabic word (letters plus combining marks) in one piece. All outputs are single,
NFC-stable code points, so Unicode normalization can never merge or split them.

Reversibility is guaranteed, not just tested: :func:`romanize` refuses any input that already
contains an output character (for example a Latin letter, an ASCII comma or digit), and refuses
any Arabic-block character it has no mapping for. On every accepted input,
``deromanize(romanize(x)) == x``.

    python -m scdg.arabic_translit check data/processed/bible/arb data/processed/bible/arb-latn

Standard library only (imported by ``data/bible/prepare_bible.py``).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCHEME = "scdg-arabic-latin-v1 (one code point per character; DIN 31635 / ISO 233 letter values)"

TABLE: dict[str, str] = {
    # hamza and its seats
    "\u0621": "\u02be",  # ء ʾ
    "\u0622": "\u00e3",  # آ ã
    "\u0623": "\u00e2",  # أ â
    "\u0624": "\u0175",  # ؤ ŵ
    "\u0625": "\u1ea1",  # إ ạ
    "\u0626": "\u0177",  # ئ ŷ
    "\u0627": "\u0101",  # ا ā
    "\u0671": "\u0227",  # ٱ ȧ (alif waṣla)
    # consonants
    "\u0628": "b", "\u062a": "t", "\u062b": "\u1e6f", "\u062c": "\u01e7", "\u062d": "\u1e25",
    "\u062e": "\u1e2b", "\u062f": "d", "\u0630": "\u1e0f", "\u0631": "r", "\u0632": "z",
    "\u0633": "s", "\u0634": "\u0161", "\u0635": "\u1e63", "\u0636": "\u1e0d", "\u0637": "\u1e6d",
    "\u0638": "\u1e93", "\u0639": "\u02bf", "\u063a": "\u0121", "\u0641": "f", "\u0642": "q",
    "\u0643": "k", "\u0644": "l", "\u0645": "m", "\u0646": "n", "\u0647": "h", "\u0648": "w",
    "\u064a": "y",
    "\u0629": "\u1e97",  # ة ẗ (tāʾ marbūṭa)
    "\u0649": "\u1ef3",  # ى ỳ (alif maqṣūra)
    # vowel marks
    "\u064e": "a", "\u064f": "u", "\u0650": "i",          # fatha, damma, kasra
    "\u064b": "\u00e1", "\u064c": "\u00fa", "\u064d": "\u00ed",  # tanwīn: á ú í
    "\u0652": "\u1d52",  # sukūn ᵒ
    "\u0651": "\u02d0",  # shadda ː
    "\u0670": "\u1d43",  # superscript (dagger) alif ᵃ
    "\u0640": "\u02cd",  # tatwīl ˍ (kept so the mapping stays total; absent from the Bible text)
    # punctuation and digits
    "\u060c": ",", "\u061b": ";", "\u061f": "?",
    **{chr(0x0660 + i): str(i) for i in range(10)},
}
INVERSE: dict[str, str] = {v: k for k, v in TABLE.items()}
OUTPUT_CHARS = frozenset(INVERSE)
assert len(INVERSE) == len(TABLE), "romanization table is not one-to-one"
assert all(len(k) == 1 and len(v) == 1 for k, v in TABLE.items())


def _is_arabic_block(c: str) -> bool:
    o = ord(c)
    return (0x0600 <= o <= 0x06FF or 0x0750 <= o <= 0x077F or 0x08A0 <= o <= 0x08FF
            or 0xFB50 <= o <= 0xFDFF or 0xFE70 <= o <= 0xFEFF)


def romanize(text: str) -> str:
    """Arabic script -> Latin, one code point per character. Raises ``ValueError`` on input
    that would make the result ambiguous (it already holds an output character) or that has an
    unmapped Arabic character."""
    out = []
    for i, c in enumerate(text):
        r = TABLE.get(c)
        if r is not None:
            out.append(r)
        elif c in OUTPUT_CHARS:
            raise ValueError(f"input already contains output character {c!r} at {i}; not reversible")
        elif _is_arabic_block(c):
            raise ValueError(f"no romanization for U+{ord(c):04X} {c!r} at {i}")
        else:
            out.append(c)
    return "".join(out)


def deromanize(text: str) -> str:
    """Exact inverse of :func:`romanize`."""
    return "".join(INVERSE.get(c, c) for c in text)


# ----- corpus helpers ----------------------------------------------------------------------------
SPLITS = ("train", "dev", "test")


def _lines(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def check_dirs(arabic: Path, latin: Path) -> dict:
    """Verify a romanized split directory against its Arabic source: same unit ids, every line
    equal to ``romanize`` of the source line and decoding back to it byte for byte, and no Arabic
    letter left. Returns per-split statistics; raises ``SystemExit`` on any mismatch."""
    stats = {}
    for split in SPLITS:
        src, dst = arabic / f"{split}.txt", latin / f"{split}.txt"
        if not src.exists():
            continue
        a, r = _lines(src), _lines(dst)
        ids_a, ids_r = _lines(arabic / f"{split}_ids.txt"), _lines(latin / f"{split}_ids.txt")
        if ids_a != ids_r:
            raise SystemExit(f"{split}: unit ids differ between {arabic} and {latin}")
        if len(a) != len(r):
            raise SystemExit(f"{split}: {len(a)} Arabic lines vs {len(r)} romanized")
        for n, (x, y) in enumerate(zip(a, r)):
            if romanize(x) != y:
                raise SystemExit(f"{split} line {n + 1}: romanized text differs from romanize(source)")
            if deromanize(y) != x:
                raise SystemExit(f"{split} line {n + 1}: round trip failed")
            if any(_is_arabic_block(c) for c in y):
                raise SystemExit(f"{split} line {n + 1}: Arabic characters left")
        stats[split] = {
            "lines": len(a),
            "chars": sum(map(len, a)),
            "utf8_bytes_arabic": sum(len(x.encode("utf-8")) for x in a),
            "utf8_bytes_latin": sum(len(y.encode("utf-8")) for y in r),
            "whitespace_tokens": sum(len(x.split()) for x in a),
            "whitespace_tokens_latin": sum(len(y.split()) for y in r),
        }
    if not stats:
        raise SystemExit(f"no split files in {arabic}")
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="verify a romanized split directory against its Arabic source")
    p.add_argument("arabic", type=Path)
    p.add_argument("latin", type=Path)
    p = sub.add_parser("romanize", help="romanize stdin to stdout")
    p = sub.add_parser("deromanize", help="invert stdin to stdout")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        import json

        print(json.dumps({"scheme": SCHEME, "splits": check_dirs(args.arabic, args.latin)}, indent=2))
        print("round trip OK", file=sys.stderr)
    else:
        fn = romanize if args.cmd == "romanize" else deromanize
        sys.stdout.write(fn(sys.stdin.read()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
