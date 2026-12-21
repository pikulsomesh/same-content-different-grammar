"""Combine per-language ``summary.json`` files into one covariate table.

    python scripts/naturalness/collect_naturalness.py results/naturalness/bible \
        --out results/naturalness/bible/naturalness.csv

Columns: lang, model_id, bpb (micro bits per UTF-8 byte over all scored text), bpb_test, ref_bpb,
gap_bpb, ratio_bpb, n_texts, ref_source. ``gap_bpb`` is the covariate entered in the analysis.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

COLS = ["lang", "model_id", "bpb", "bpb_test", "bpb_dev", "ref_bpb", "gap_bpb", "ratio_bpb", "n_texts", "ref_n_texts", "ref_source"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    rows = []
    for p in sorted(Path(args.root).glob("*/summary.json")):
        s = json.loads(p.read_text())
        a = s.get("all", {})
        rows.append(
            {
                "lang": s["lang"],
                "model_id": s.get("model_id") or "",
                "bpb": a.get("bpb", ""),
                "bpb_test": s.get("test", {}).get("bpb", ""),
                "bpb_dev": s.get("dev", {}).get("bpb", ""),
                "ref_bpb": a.get("ref_bpb", ""),
                "gap_bpb": a.get("gap_bpb", ""),
                "ratio_bpb": a.get("ratio_bpb", ""),
                "n_texts": a.get("n_texts", ""),
                "ref_n_texts": a.get("ref_n_texts", ""),
                "ref_source": s.get("ref_source") or "",
            }
        )
    out = Path(args.out or Path(args.root) / "naturalness.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"| lang | model | bpb | ref bpb | gap |\n|---|---|---|---|---|")
    for r in rows:
        fmt = lambda v: f"{v:.3f}" if isinstance(v, float) else str(v)  # noqa: E731
        print(f"| {r['lang']} | {r['model_id'].split('/')[-1]} | {fmt(r['bpb'])} | {fmt(r['ref_bpb'])} | {fmt(r['gap_bpb'])} |")
    print(f"\nwrote {out} ({len(rows)} languages)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
