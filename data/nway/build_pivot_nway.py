#!/usr/bin/env python3
"""Build an N-way content-aligned corpus from English-paired bitexts (OPUS Moses format).

Each input pair (for example OpenSubtitles.en-tr.en / OpenSubtitles.en-tr.tr) aligns English to
one other language. A row of the output is one English sentence that occurs in *every* pair,
together with that sentence's translation from each pair. Rows are keyed on the normalized
English text, so line i of every output file expresses the same content.

    --measure   only report how many rows the full intersection has, and how many it would
                have if each language were dropped (to pick languages and the largest slice)
    (default)   write <out>/<name>.<lang> for the pivot and every language, and <out>/<name>.ids,
                whose first space-separated field is the source document (e.g. the movie) of the
                row, taken from the first pair's .ids file when it exists

The output has the same layout as the UN six-way files, so data/un/prepare_un_slices.py can cut
it into slices with --src <out> --prefix <name> --langs <pivot> <langs...>.

Caveats, recorded in the output README.md:
* For an English sentence that occurs several times in a pair, the first translation is kept.
  Short, frequent lines ("Yes.", "Thank you.") therefore get one translation each.
* The row order and the document ids follow the first pair given in --langs, so put the
  language whose pair has the most reliable document structure first.

Memory: one dictionary entry per English sentence of the first pair (roughly 150 bytes each);
put a small pair first. Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import gzip
import io
import unicodedata
import zipfile
from pathlib import Path

_WS = re.compile(r"\s+")


def normalize(line: str) -> str:
    return _WS.sub(" ", unicodedata.normalize("NFC", line).replace("\ufeff", "")).strip()


def key_of(text: str) -> bytes:
    return hashlib.blake2b(text.encode("utf-8"), digest_size=8).digest()


def _zip_member(pairs: Path, pair: str, suffix: str):
    """Find a member ending in .<pair>.<suffix> inside an OPUS <pair>.txt.zip (read without unzipping)."""
    for z in sorted(pairs.rglob(f"{pair}.txt.zip")):
        with zipfile.ZipFile(z) as zf:
            for name in zf.namelist():
                if name.endswith(f".{pair}.{suffix}"):
                    return f"{z}::{name}"
    return None


def open_text(ref):
    """Open a plain file, a .gz file, or a 'archive.zip::member' reference as UTF-8 text."""
    ref = str(ref)
    if "::" in ref:
        z, member = ref.split("::", 1)
        zf = zipfile.ZipFile(z)
        return io.TextIOWrapper(zf.open(member), encoding="utf-8", errors="replace", newline="\n")
    if ref.endswith(".gz"):
        return gzip.open(ref, "rt", encoding="utf-8", errors="replace", newline="\n")
    # newline="\n": a stray \r inside a line must not split it, or every later row would shift
    return open(ref, encoding="utf-8", errors="replace", newline="\n")


def pair_files(pairs: Path, pivot: str, lang: str):
    """Locate a pair's files: unzipped Moses files, gzipped ones, or members of the OPUS zip."""
    pair = f"{lang}-{pivot}" if lang < pivot else f"{pivot}-{lang}"

    def find(suffix):
        for pattern in (f"*.{pair}.{suffix}", f"*.{pair}.{suffix}.gz"):
            hits = sorted(pairs.rglob(pattern))
            if hits:
                return hits[0]
        return _zip_member(pairs, pair, suffix)

    piv, oth = find(pivot), find(lang)
    if not piv or not oth:
        sys.exit(f"error: no *.{pair}.{pivot} / *.{pair}.{lang} files (or {pair}.txt.zip) under {pairs}")
    return piv, oth, find("ids")


def doc_from_ids(line: str, pivot: str) -> str:
    """OPUS .ids lines hold the two source documents; use the pivot side's directory."""
    for field in line.rstrip("\n").split("\t"):
        if field.startswith(pivot + "/"):
            path = field[len(pivot) + 1:]
            return path.rsplit("/", 1)[0] if "/" in path else path
    return line.split("\t", 1)[0].strip() or "unknown"


def stream(piv, oth, ids):
    """Yield (english, other, idsline) for rows where both sides are non-empty."""
    with open_text(piv) as fp, open_text(oth) as fo:
        fi = open_text(ids) if ids else None
        try:
            for e, o in zip(fp, fo, strict=True):
                i = fi.readline() if fi else ""
                e, o = normalize(e), normalize(o)
                if e and o:
                    yield e, o, i
        finally:
            if fi:
                fi.close()


def measure(args, files):
    langs = args.langs
    base = langs[0]
    t0 = time.time()
    info: dict[bytes, list[int]] = {}  # key -> [mask, english bytes]
    for e, _, _ in stream(*files[base]):
        k = key_of(e)
        if k not in info:
            info[k] = [1, len(e.encode("utf-8")) + 1]
    print(f"  {base}: {len(info):,} distinct English sentences ({time.time() - t0:.0f}s)", file=sys.stderr)
    for j, lang in enumerate(langs[1:], start=1):
        bit = 1 << j
        hits = 0
        for e, _, _ in stream(*files[lang]):
            v = info.get(key_of(e))
            if v is not None and not v[0] & bit:
                v[0] |= bit
                hits += 1
        print(f"  {lang}: {hits:,} of them also in this pair ({time.time() - t0:.0f}s)", file=sys.stderr)
    full = (1 << len(langs)) - 1
    rows, en_bytes = 0, 0
    drop = {lang: [0, 0] for lang in langs[1:]}
    for mask, nb in info.values():
        if mask == full:
            rows += 1
            en_bytes += nb
        for j, lang in enumerate(langs[1:], start=1):
            if mask | (1 << j) == full:
                drop[lang][0] += 1
                drop[lang][1] += nb
    report = {
        "langs": [args.pivot] + langs,
        "rows_all": rows,
        "english_mb_all": round(en_bytes / 1e6, 2),
        "if_dropped": {lang: {"rows": r, "english_mb": round(b / 1e6, 2)} for lang, (r, b) in drop.items()},
        "note": f"counts are over English sentences of the {base} pair; rerun without {base} to see the effect of dropping it",
    }
    print(json.dumps(report, indent=2))
    return report


def build(args, files):
    langs = args.langs
    base = langs[0]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    keys: set[bytes] = set()
    for e, _, _ in stream(*files[base]):
        keys.add(key_of(e))
    for lang in langs[1:]:
        present = set()
        for e, _, _ in stream(*files[lang]):
            k = key_of(e)
            if k in keys:
                present.add(k)
        keys = present
        print(f"  after {lang}: {len(keys):,} rows ({time.time() - t0:.0f}s)", file=sys.stderr)
    if not keys:
        sys.exit("error: the intersection is empty")

    order: dict[bytes, int] = {}
    with open(out / f"{args.name}.{args.pivot}", "w", encoding="utf-8", newline="\n") as fe, \
         open(out / f"{args.name}.{base}", "w", encoding="utf-8", newline="\n") as fb, \
         open(out / f"{args.name}.ids", "w", encoding="utf-8", newline="\n") as fi:
        for e, o, idl in stream(*files[base]):
            k = key_of(e)
            if k in keys and k not in order:
                order[k] = len(order)
                fe.write(e + "\n")
                fb.write(o + "\n")
                doc = doc_from_ids(idl, args.pivot) if idl else f"block{len(order) // args.pseudo_doc_lines}"
                fi.write(f"{doc} {base}\n")
    n = len(order)
    for lang in langs[1:]:
        texts: list[str | None] = [None] * n
        for e, o, _ in stream(*files[lang]):
            idx = order.get(key_of(e))
            if idx is not None and texts[idx] is None:
                texts[idx] = o
        missing = sum(t is None for t in texts)
        if missing:
            sys.exit(f"error: {missing} rows lost for {lang}; inputs changed between passes?")
        with open(out / f"{args.name}.{lang}", "w", encoding="utf-8", newline="\n") as f:
            for t in texts:
                f.write(t + "\n")
        print(f"  wrote {lang} ({time.time() - t0:.0f}s)", file=sys.stderr)

    (out / "README.md").write_text(
        f"# {args.name}\n\nEnglish-pivot N-way corpus built by data/nway/build_pivot_nway.py from "
        f"{Path(args.pairs)}.\n\nLanguages: {', '.join([args.pivot] + langs)}. Rows: {n:,}.\n"
        "Line i of every file expresses the same English sentence. Row order and document ids follow the "
        f"{base} pair. For repeated English sentences the first translation in each pair is kept.\n",
        encoding="utf-8",
    )
    print(f"wrote {n:,} rows to {out}", file=sys.stderr)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pairs", required=True, help="directory holding the OPUS Moses pairs (unzipped, gzipped, or the downloaded <pair>.txt.zip)")
    p.add_argument("--langs", nargs="+", required=True, help="non-pivot languages; the first one fixes row order")
    p.add_argument("--pivot", default="en")
    p.add_argument("--out", default="data/raw/nway")
    p.add_argument("--name", default="nway", help="output file prefix")
    p.add_argument("--measure", action="store_true", help="only report intersection sizes")
    p.add_argument("--pseudo-doc-lines", type=int, default=100)
    args = p.parse_args(argv)
    if args.pivot in args.langs:
        p.error("--langs must not include the pivot")
    files = {lang: pair_files(Path(args.pairs), args.pivot, lang) for lang in args.langs}
    return measure(args, files) if args.measure else build(args, files)


if __name__ == "__main__":
    main()
