#!/usr/bin/env python3
"""Build content-aligned scale slices of the UN Parallel Corpus six-way subcorpus.

Input: the extracted six-way files UNv1.0.6way.{ar,en,es,fr,ru,zh} (line i is the same
sentence in every language) and, if present, UNv1.0.6way.ids (first space-separated field of
line i is the id of the document that line i comes from).

Any other line-aligned N-way corpus with the same layout works too (for example the OpenSubtitles
set built by data/nway/build_pivot_nway.py): pass --prefix, --langs and --anchor.

Output (default under data/processed/un/):

    <lang>/test.txt            held-out documents, identical lines in every language
    <lang>/valid.txt           held-out documents for early checks / tuning
    <lang>/train_5MB.txt       nested training slices: 5MB ⊂ 50MB ⊂ 500MB
    <lang>/train_50MB.txt
    <lang>/train_500MB.txt
    ids/<split>.tsv            source line number and document id of every output line
    manifest.json              settings, filter counts, and per-language lines/bytes/chars/sha256

Design (see data/un/README.md for the reasoning):

* Content is identical across languages by construction: every filter drops or keeps a whole
  six-way row, never one language's side of it.
* Slice sizes are measured on the English side (UTF-8 bytes, newline included). The other
  languages hold exactly the same sentences, so their byte counts differ; the manifest records
  them (the "byte premium").
* Held-out splits are whole documents, so no document contributes to both training and
  evaluation. They are drawn first and are the same for every slice size.
* Training documents are put in a random order (fixed seed) and slices are prefixes of that
  order, so the smaller slices are nested inside the larger ones. The last document of a slice
  is cut at a line boundary so the English side never exceeds the target.
* Lines are written in original corpus order within each split.

Only the Python standard library is used. On a synthetic 1M-row test it used about 110 MB of
memory and 50 s on a small Linux container, so expect roughly 1.5 GB and 5-10 minutes for the
full 11.4M-line corpus.
"""

from __future__ import annotations

import argparse
import array
import gzip
import hashlib
import json
import random
import re
import sys
import time
import unicodedata
from contextlib import ExitStack
from pathlib import Path

LANGS = ("ar", "en", "es", "fr", "ru", "zh")
ANCHOR = "en"
NOT_TRAIN = 255  # tier value for rows outside every training slice
TEST, VALID = 254, 253

_WS = re.compile(r"\s+")


def parse_size(text: str) -> int:
    """'5MB' -> 5_000_000 (decimal megabytes, as in Arzt et al. / Goldfish)."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([KMG]?B)\s*", text, re.IGNORECASE)
    if not m:
        raise argparse.ArgumentTypeError(f"bad size {text!r}; use e.g. 5MB, 500KB, 1GB")
    scale = {"B": 1, "KB": 10**3, "MB": 10**6, "GB": 10**9}[m.group(2).upper()]
    return int(float(m.group(1)) * scale)


def size_label(n: int) -> str:
    for unit, scale in (("GB", 10**9), ("MB", 10**6), ("KB", 10**3)):
        if n >= scale and n % scale == 0:
            return f"{n // scale}{unit}"
    return f"{n}B"


def normalize(line: str) -> str:
    """NFC, drop byte-order marks, collapse internal whitespace runs to one space, strip ends."""
    return _WS.sub(" ", unicodedata.normalize("NFC", line).replace("\ufeff", "")).strip()


_NON_WORD = re.compile(r"[\W_]+")


def overlap_key(lang_index: int, text: str) -> bytes | None:
    """Loose key for held-out overlap: case-folded, punctuation and spaces removed, per language.

    "Yes." and "Yes!" share a key, so does a translation shared by two different English lines.
    Returns None for lines with no letters or digits.
    """
    core = _NON_WORD.sub("", text.casefold())
    if not core:
        return None
    return hashlib.blake2b(f"{lang_index}\x00{core}".encode("utf-8"), digest_size=8).digest()


def find_sources(src: Path, langs, prefix: str = "UNv1.0.6way") -> tuple[dict[str, Path], Path | None]:
    files = {}
    for lang in langs:
        hits = sorted(src.rglob(f"{prefix}.{lang}")) or sorted(src.rglob(f"{prefix}.{lang}.gz"))
        if not hits:
            sys.exit(f"error: {prefix}.{lang} not found under {src}")
        files[lang] = hits[0]
    ids = sorted(src.rglob(f"{prefix}.ids")) or sorted(src.rglob(f"{prefix}.ids.gz"))
    return files, (ids[0] if ids else None)


def _open_in(path: Path, newline=None):
    """Open an input as UTF-8 text; a .gz name is decompressed on the fly (saves ~10 GB for the UN corpus)."""
    if str(path).endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", newline=newline)
    return open(path, encoding="utf-8", newline=newline)


def open_rows(stack: ExitStack, files: dict[str, Path], ids_path: Path | None):
    handles = [stack.enter_context(_open_in(files[lang], newline="\n")) for lang in files]
    ids = stack.enter_context(_open_in(ids_path, newline="\n")) if ids_path else None
    return handles, ids


def scan(args, files, ids_path):
    """Pass 1: decide which rows survive the filters; record English size and document index."""
    keep = bytearray()
    en_bytes = array.array("I")
    doc_of = array.array("I")
    doc_names: list[str] = []
    seen: set[bytes] = set()
    counts = {"rows": 0, "empty": 0, "too_long": 0, "ratio": 0, "duplicate": 0, "kept": 0}
    langs = list(files)
    ai = langs.index(args.anchor)
    doc_index: dict[str, int] = {}
    t0 = time.time()

    with ExitStack() as stack:
        handles, ids = open_rows(stack, files, ids_path)
        for i, rows in enumerate(zip(*handles, strict=True)):
            if args.max_rows and i >= args.max_rows:
                break
            counts["rows"] += 1
            if ids is not None:
                id_line = ids.readline()
                if not id_line:
                    sys.exit(f"error: {ids_path} has fewer lines than the text files (row {i})")
                doc = id_line.split(" ", 1)[0].strip()
            else:
                doc = f"block{i // args.pseudo_doc_lines}"
            # look ids up rather than compare with the previous line: a document whose lines are not
            # consecutive must still be one document, or it could land in both test and train
            idx = doc_index.setdefault(doc, len(doc_names))
            if idx == len(doc_names):
                doc_names.append(doc)
            doc_of.append(idx)

            texts = [normalize(r) for r in rows]
            en = texts[ai]
            nbytes = len(en.encode("utf-8")) + 1
            ok = True
            if any(not t for t in texts):
                counts["empty"] += 1
                ok = False
            elif any(len(t) > args.max_chars for t in texts):
                counts["too_long"] += 1
                ok = False
            elif args.max_ratio:
                lens = [len(t.encode("utf-8")) for t in texts]
                if max(lens) > args.max_ratio * min(lens):
                    counts["ratio"] += 1
                    ok = False
            if ok and args.dedup:
                key = hashlib.blake2b(en.encode("utf-8"), digest_size=8).digest()
                if key in seen:
                    counts["duplicate"] += 1
                    ok = False
                else:
                    seen.add(key)
            keep.append(1 if ok else 0)
            en_bytes.append(nbytes if ok else 0)
            counts["kept"] += ok
            if counts["rows"] % 1_000_000 == 0:
                print(f"  scanned {counts['rows']:,} rows ({time.time() - t0:.0f}s)", file=sys.stderr)
        if ids is not None and not args.max_rows and ids.readline():
            sys.exit(f"error: {ids_path} has more lines than the text files")
    seen.clear()
    return keep, en_bytes, doc_of, doc_names, counts


def heldout_overlap(files, keep, tier) -> tuple[bytearray, int]:
    """Flag kept non-held-out rows whose text, in any language, matches a held-out line of that
    language (``overlap_key``). English is deduplicated exactly, but two different English lines can
    share one translation ("Yes." / "Yeah." -> "Evet."), which would put test text into training for
    some languages only and make their test sets easier."""
    held: set[bytes] = set()
    with ExitStack() as stack:
        handles, _ = open_rows(stack, files, None)
        for i, rows in enumerate(zip(*handles)):
            if i >= len(tier):
                break
            if tier[i] in (TEST, VALID):
                held.update(k for j, r in enumerate(rows) if (k := overlap_key(j, normalize(r))) is not None)
    bad = bytearray(len(tier))
    n_bad = 0
    with ExitStack() as stack:
        handles, _ = open_rows(stack, files, None)
        for i, rows in enumerate(zip(*handles)):
            if i >= len(tier):
                break
            if keep[i] and tier[i] not in (TEST, VALID):
                if any(overlap_key(j, normalize(r)) in held for j, r in enumerate(rows)):
                    bad[i] = 1
                    n_bad += 1
    return bad, n_bad


def assign(args, keep, en_bytes, doc_of, n_docs, files=None, counts=None):
    """Give each row a tier: TEST, VALID, slice index k (row is in slices k..end) or NOT_TRAIN.

    With ``files``, training rows that overlap the held-out lines (``heldout_overlap``) are left
    out of every slice; their number goes to ``counts["heldout_overlap"]``."""
    doc_rows: list[list[int]] = [[] for _ in range(n_docs)]
    for i, k in enumerate(keep):
        if k:
            doc_rows[doc_of[i]].append(i)
    docs = [d for d in range(n_docs) if doc_rows[d]]
    rng = random.Random(args.seed)
    rng.shuffle(docs)

    tier = bytearray([NOT_TRAIN]) * len(keep)
    pos = 0

    def take_docs(budget: int, label: int) -> int:
        nonlocal pos
        used = 0
        while pos < len(docs) and used < budget:
            for i in doc_rows[docs[pos]]:
                tier[i] = label
                used += en_bytes[i]
            pos += 1
        return used

    heldout = {"test": take_docs(args.test_size, TEST), "valid": take_docs(args.valid_size, VALID)}
    bad = None
    if files is not None:
        bad, n_bad = heldout_overlap(files, keep, tier)
        if counts is not None:
            counts["heldout_overlap"] = n_bad

    sizes = sorted(args.sizes)
    slice_used = [0] * len(sizes)
    total = 0
    k = 0
    done = False
    while pos < len(docs) and not done:
        for i in doc_rows[docs[pos]]:
            if bad is not None and bad[i]:
                continue
            while k < len(sizes) and total + en_bytes[i] > sizes[k]:
                slice_used[k] = total  # slice k is full; later rows belong to larger slices only
                k += 1
            if k == len(sizes):
                done = True
                break
            tier[i] = k
            total += en_bytes[i]
        pos += 1
    for j in range(k, len(sizes)):
        slice_used[j] = total
    short = [size_label(s) for s, u in zip(sizes, slice_used) if u < s * (1 - args.tolerance)]
    if short:
        sys.exit(f"error: not enough training text for slice(s) {short}; English bytes available: {total:,}")
    return tier, sizes, heldout, slice_used


def write(args, files, doc_of, doc_names, tier, sizes):
    out = Path(args.out)
    split_names = ["test", "valid"] + [f"train_{size_label(s)}" for s in sizes]
    (out / "ids").mkdir(parents=True, exist_ok=True)
    for lang in files:
        (out / lang).mkdir(parents=True, exist_ok=True)

    stats = {s: {lang: {"lines": 0, "bytes": 0, "chars": 0} for lang in files} for s in split_names}
    digests = {s: {lang: hashlib.sha256() for lang in files} for s in split_names}
    langs = list(files)

    with ExitStack() as stack:
        handles, _ = open_rows(stack, files, None)
        outs = {
            s: [stack.enter_context(open(out / lang / f"{s}.txt", "w", encoding="utf-8", newline="\n")) for lang in langs]
            for s in split_names
        }
        id_outs = {s: stack.enter_context(open(out / "ids" / f"{s}.tsv", "w", encoding="utf-8")) for s in split_names}
        for f in id_outs.values():
            f.write("source_line\tdoc_id\n")

        n = len(tier)
        for i, rows in enumerate(zip(*handles)):
            if i >= n:
                break
            t = tier[i]
            if t == NOT_TRAIN:
                continue
            if t == TEST:
                targets = ["test"]
            elif t == VALID:
                targets = ["valid"]
            else:
                targets = split_names[2 + t:]
            texts = [normalize(r) + "\n" for r in rows]
            for s in targets:
                id_outs[s].write(f"{i}\t{doc_names[doc_of[i]]}\n")
                for j, lang in enumerate(langs):
                    text = texts[j]
                    data = text.encode("utf-8")
                    outs[s][j].write(text)
                    st = stats[s][lang]
                    st["lines"] += 1
                    st["bytes"] += len(data)
                    st["chars"] += len(text)
                    digests[s][lang].update(data)

    for s in split_names:
        for lang in langs:
            stats[s][lang]["sha256"] = digests[s][lang].hexdigest()
        en_b = stats[s][args.anchor]["bytes"]
        for lang in langs:
            stats[s][lang]["bytes_vs_en"] = round(stats[s][lang]["bytes"] / en_b, 4) if en_b else None
    return split_names, stats


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src", required=True, help="directory containing the extracted UNv1.0.6way.* files")
    p.add_argument("--out", default="data/processed/un", help="output directory")
    p.add_argument("--langs", nargs="+", default=list(LANGS), help="languages (default: the six UN languages)")
    p.add_argument("--prefix", default="UNv1.0.6way", help="input files are <prefix>.<lang> and <prefix>.ids")
    p.add_argument("--anchor", default=ANCHOR, help="language whose UTF-8 bytes define slice sizes")
    p.add_argument("--source-name", default="United Nations Parallel Corpus v1.0, six-way subcorpus "
                   "(Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016)", help="source description for the manifest")
    p.add_argument("--acknowledgement", default="Source: United Nations.")
    p.add_argument("--sizes", nargs="+", type=parse_size, default=[parse_size(s) for s in ("5MB", "50MB", "500MB")],
                   help="training slice sizes, measured on the English side (default: 5MB 50MB 500MB)")
    p.add_argument("--test-size", type=parse_size, default=parse_size("2MB"), help="held-out test set, English bytes")
    p.add_argument("--valid-size", type=parse_size, default=parse_size("1MB"), help="held-out validation set, English bytes")
    p.add_argument("--seed", type=int, default=20261220, help="document shuffle seed")
    p.add_argument("--no-dedup", dest="dedup", action="store_false",
                   help="keep repeated English lines (default: keep only the first occurrence)")
    p.add_argument("--max-chars", type=int, default=2000, help="drop rows where any side is longer than this")
    p.add_argument("--max-ratio", type=float, default=0.0,
                   help="drop rows whose longest side exceeds this multiple of the shortest, in bytes (0 = off)")
    p.add_argument("--pseudo-doc-lines", type=int, default=100,
                   help="without UNv1.0.6way.ids, treat each block of this many lines as one document")
    p.add_argument("--tolerance", type=float, default=0.01,
                   help="fail if a slice falls more than this fraction short of its target")
    p.add_argument("--max-rows", type=int, default=0, help="read only the first N rows (for quick trials)")
    args = p.parse_args(argv)

    if args.anchor not in args.langs:
        p.error("--anchor must be one of --langs")
    files, ids_path = find_sources(Path(args.src), args.langs, args.prefix)
    if ids_path is None:
        print(f"warning: {args.prefix}.ids not found; using {args.pseudo_doc_lines}-line blocks as documents",
              file=sys.stderr)

    t0 = time.time()
    print("pass 1: scanning and filtering", file=sys.stderr)
    keep, en_bytes, doc_of, doc_names, counts = scan(args, files, ids_path)
    print(f"  {counts}", file=sys.stderr)
    print("pass 1b: removing training rows that overlap held-out lines", file=sys.stderr)
    tier, sizes, heldout, slice_used = assign(args, keep, en_bytes, doc_of, len(doc_names), files, counts)
    print(f"  {counts['heldout_overlap']:,} training rows overlap held-out text in some language", file=sys.stderr)
    del keep, en_bytes
    print("pass 2: writing splits", file=sys.stderr)
    split_names, stats = write(args, files, doc_of, doc_names, tier, sizes)

    manifest = {
        "source": args.source_name,
        "acknowledgement": args.acknowledgement,
        "anchor_language": args.anchor,
        "source_files": {lang: str(f) for lang, f in files.items()},
        "ids_file": str(ids_path) if ids_path else None,
        "settings": {
            "sizes_bytes_en": sizes,
            "test_size_bytes_en": args.test_size,
            "valid_size_bytes_en": args.valid_size,
            "seed": args.seed,
            "dedup_on_english": args.dedup,
            "heldout_overlap_removed": "training rows whose case-folded, punctuation-free text matches a "
            "test/valid line in any language are excluded from every slice",
            "max_chars": args.max_chars,
            "max_ratio": args.max_ratio,
            "normalization": "NFC, whitespace runs collapsed to one space, stripped",
            "size_unit": f"UTF-8 bytes of the {args.anchor} side, one newline per line included; 1MB = 10^6 bytes",
            "max_rows": args.max_rows or None,
        },
        "filter_counts": counts,
        "documents": len(doc_names),
        "splits": stats,
        "seconds": round(time.time() - t0, 1),
    }
    with open(Path(args.out) / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    for s in split_names:
        line = "  ".join(f"{lang}={stats[s][lang]['bytes'] / 1e6:.2f}MB" for lang in files)
        print(f"{s:>12}: {stats[s][args.anchor]['lines']:>9,} lines  {line}", file=sys.stderr)
    print(f"wrote {args.out}/manifest.json in {manifest['seconds']}s", file=sys.stderr)


if __name__ == "__main__":
    main()
