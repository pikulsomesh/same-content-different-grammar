#!/usr/bin/env python3
"""Byte premium of each language on the project's own parallel corpus.

Byte premium (Arnett, Chang & Bergen 2024, https://arxiv.org/abs/2403.00686)
is the number of UTF-8 bytes a language needs for the same content as
English. The published table (typology/data/byte_premium.csv) mixes NLLB,
FLORES and Bible sources; for the regression covariate we want one source
for all 50 languages, so this script recomputes it on the verses actually
used for training.

Input: a directory with one UTF-8 file per language, named <lang>.txt, one
aligned segment per line (line i is the same verse in every file).
Output: CSV with, per language,
  * byte_premium_total  = sum(bytes_L) / sum(bytes_eng) over shared lines
  * byte_premium_ols    = slope of bytes_L on bytes_eng through the origin
                          (the tool's "byte_coef" style estimate)
  * chars_premium_total = same ratio in Unicode code points
  * bytes_per_char
Lines empty in either language are skipped pairwise.

Usage:
  python typology/scripts/byte_premium_corpus.py --aligned DIR --ref eng \
      --out typology/data/byte_premium_bible.csv
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def lines(p: Path) -> list[str]:
    return p.read_text(encoding="utf-8").split("\n")


def premium(lang: list[str], ref: list[str]) -> dict:
    if len(lang) != len(ref):
        raise ValueError(f"line counts differ: {len(lang)} vs {len(ref)}")
    bl = br = cl = cr = 0
    sxy = sxx = 0.0
    n = 0
    for a, b in zip(lang, ref):
        a, b = a.strip(), b.strip()
        if not a or not b:
            continue
        x, y = len(b.encode("utf-8")), len(a.encode("utf-8"))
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
        "n_lines": n,
        "byte_premium_total": round(bl / br, 4),
        "byte_premium_ols": round(sxy / sxx, 4),
        "chars_premium_total": round(cl / cr, 4),
        "bytes_per_char": round(bl / cl, 4),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aligned", type=Path, required=True)
    ap.add_argument("--ref", default="eng")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    ref = lines(a.aligned / f"{a.ref}.txt")
    rows = []
    for p in sorted(a.aligned.glob("*.txt")):
        rows.append({"lang": p.stem, **premium(lines(p), ref)})
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
