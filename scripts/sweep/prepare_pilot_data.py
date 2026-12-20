"""Build the hyperparameter-pilot data for English, Turkish and Mandarin from eBible.

The pilot never touches the held-out test books named in the pre-registration or
the data pipeline (see TEST_BOOKS). It tunes on a *development* book
carved out of the training books (Mark by default), written as the ``dev`` split; no ``test``
split exists in pilot data, so nothing can score a held-out book by accident. Train with
``scdg.train --eval-split dev``. Layout::

    <out>/<lang>/train.txt   one verse per line
    <out>/<lang>/dev.txt     dev verses (line i = same verse in every language)
    <out>/<lang>/dev_ids.txt

Usage::

    python scripts/sweep/prepare_pilot_data.py --out data/processed/pilot --scope nt
"""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path

EBIBLE = "https://raw.githubusercontent.com/BibleNLP/ebible/main"
# Pilot translations: the Bible arm's picks for these languages.
TRANSLATIONS = {"eng": "eng-engfbv", "tur": "tur-turytc", "cmn": "cmn-cmn_cu89s"}
# Held-out books are never read by the pilot. Both candidate NT test sets are excluded until the
# pre-registration and the data pipeline agree on one: prereg v0 (ROM, 1CO, HEB; ISA in the full-Bible
# case) and the alignment split (GAL EPH PHP COL 1TH 2TH JAS 1PE).
TEST_BOOKS = {"ROM", "1CO", "HEB", "ISA", "GAL", "EPH", "PHP", "COL", "1TH", "2TH", "JAS", "1PE"}
NT_BOOKS = (
    "MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV"
).split()


def fetch(url: str, dest: Path) -> list[str]:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, dest)
    return dest.read_text(encoding="utf-8").split("\n")


def build(out: Path, raw: Path, scope: str, dev_books: set[str], translations: dict[str, str]) -> dict:
    vref = fetch(f"{EBIBLE}/metadata/vref.txt", raw / "vref.txt")
    texts = {
        lang: fetch(f"{EBIBLE}/corpus/{tid}.txt", raw / f"{tid}.txt") for lang, tid in translations.items()
    }
    n = len(vref)
    keep = []
    for i in range(n):
        if not vref[i].strip():
            continue
        book = vref[i].split()[0]
        if book in TEST_BOOKS or (scope == "nt" and book not in NT_BOOKS):
            continue
        ok = True
        for lines in texts.values():
            cur = lines[i].strip() if i < len(lines) else ""
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
            # drop empty verses, merged-range placeholders, and the verse that absorbed a range
            if not cur or cur == "<range>" or nxt == "<range>":
                ok = False
                break
        if ok:
            keep.append(i)
    split = {"train": [i for i in keep if vref[i].split()[0] not in dev_books],
             "dev": [i for i in keep if vref[i].split()[0] in dev_books]}
    for lang, lines in texts.items():
        d = out / lang
        d.mkdir(parents=True, exist_ok=True)
        for name, idx in split.items():
            (d / f"{name}.txt").write_text("".join(lines[i].strip() + "\n" for i in idx), encoding="utf-8")
            (d / f"{name}_ids.txt").write_text("".join(vref[i].strip() + "\n" for i in idx), encoding="utf-8")
    return {k: len(v) for k, v in split.items()}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="data/processed/pilot")
    p.add_argument("--raw", default="data/raw/ebible")
    p.add_argument("--scope", choices=["nt", "full"], default="nt")
    p.add_argument("--dev-books", default="MRK", help="comma-separated USFM book codes used as dev split")
    args = p.parse_args(argv)
    counts = build(Path(args.out), Path(args.raw), args.scope, set(args.dev_books.split(",")), TRANSLATIONS)
    print(f"{args.scope}: {counts['train']} train / {counts['dev']} dev verses per language")


if __name__ == "__main__":
    main()
