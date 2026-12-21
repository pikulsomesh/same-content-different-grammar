#!/usr/bin/env python3
"""Compute per-language corpus covariates on the processed Bible data.

Build the data first (about a minute, needs GitHub raw access):

    python data/bible/prepare_bible.py all --out data/processed/bible

then:

    python scripts/corpus_stats.py --data data/processed/bible \
        --selection data/bible/selection.csv --out data/bible/covariates.csv

Column definitions are in ``src/scdg/corpus_stats.py``. Takes a few minutes on
one CPU core (most of it is training the 50 BPE tokenizers).
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.corpus_stats import language_row, read_lines, read_selection, write_csv  # noqa: E402


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", type=Path, default=ROOT / "data/processed/bible")
    ap.add_argument("--selection", type=Path, default=ROOT / "data/bible/selection.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "data/bible/covariates.csv")
    ap.add_argument("--ref", default="eng", help="reference language for the byte premium")
    ap.add_argument("--vocab-size", type=int, default=4096, help="BPE vocabulary (configs/bible.yaml)")
    ap.add_argument("--mattr-window", type=int, default=500)
    ap.add_argument("--no-bpe", action="store_true", help="skip BPE statistics")
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)

    sel = read_selection(a.selection)
    langs = [l for l in sel if (a.data / l / "train.txt").exists()]
    missing = sorted(set(sel) - set(langs))
    if missing:
        print(f"warning: no processed data for {', '.join(missing)}", file=sys.stderr)
    if not langs:
        sys.exit(f"no languages found under {a.data}")
    ref = read_lines(a.data / "aligned" / f"{a.ref}.txt")
    args = [(a.data, l, ref, sel[l], a.vocab_size, a.mattr_window, not a.no_bpe) for l in langs]
    if a.jobs > 1:
        with ProcessPoolExecutor(a.jobs) as ex:
            rows = list(ex.map(language_row, *zip(*args)))
    else:
        rows = [language_row(*x) for x in args]
    write_csv(rows, a.out)
    print(f"wrote {len(rows)} languages to {a.out}")


if __name__ == "__main__":
    main()
