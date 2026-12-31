#!/usr/bin/env python3
"""Exploratory: does the Goldfish naturalness gap track final Bible-arm surprisal?

    git fetch origin progress && mkdir -p build/prog && git archive origin/progress interim | tar -x -C build/prog
    python scripts/naturalness/gap_vs_surprisal.py --seed-summary build/prog/interim/analysis/tables/seed_summary.csv

Spearman and Pearson correlations (with 95% language-bootstrap intervals) between the naturalness gap
(results/naturalness/bible/naturalness.csv) and each language's seed-mean log2 bits per verse, for all
natural languages with a Goldfish model and for those whose Goldfish training data should contain no
religious text (configs/goldfish_models.csv, bible_in_training == "no"). Esperanto is left out (not in H1-H3).
Not registered; numpy only; ties in ranks are broken by order (no ties occur in these data).
"""
import argparse
import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def rank(a):
    a = np.asarray(a)
    r = np.empty(len(a))
    r[a.argsort()] = np.arange(len(a))
    return r


def spearman(x, y):
    return float(np.corrcoef(rank(x), rank(y))[0, 1])


def pearson(x, y):
    return float(np.corrcoef(x, y)[0, 1])


def boot(x, y, f, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    x, y = np.asarray(x), np.asarray(y)
    v = [f(x[i], y[i]) for i in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return np.percentile(v, [2.5, 97.5])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed-summary", required=True)
    a = ap.parse_args()
    gap = {r["lang"]: float(r["gap_bpb"]) for r in csv.DictReader(open(ROOT / "results/naturalness/bible/naturalness.csv"))
           if r["gap_bpb"]}
    exp = {r["lang"]: r["bible_in_training"] for r in csv.DictReader(open(ROOT / "configs/goldfish_models.csv"))}
    m = {(r["tokenizer"], r["lang"]): float(r["mean"]) for r in csv.DictReader(open(a.seed_summary))
         if r["arm"] == "bible" and r["metric"] == "mean_log2_bits"}
    print("| tokenizer | languages | n | Spearman [95%] | Pearson [95%] |\n|---|---|---:|---|---|")
    for tok in ("bpe", "byte"):
        for name, keep in (("all with Goldfish", lambda l: True), ("no religious text in Goldfish", lambda l: exp.get(l) == "no")):
            L = [l for l in gap if (tok, l) in m and l != "epo" and keep(l)]
            x, y = [gap[l] for l in L], [m[(tok, l)] for l in L]
            s, p = spearman(x, y), pearson(x, y)
            bs, bp = boot(x, y, spearman), boot(x, y, pearson)
            print(f"| {tok} | {name} | {len(L)} | {s:.3f} [{bs[0]:.2f}, {bs[1]:.2f}] | {p:.3f} [{bp[0]:.2f}, {bp[1]:.2f}] |")
    for g in ("no", "possible"):
        v = [gap[l] for l in gap if exp.get(l) == g and l != "epo"]
        print(f"mean gap, exposure={g}: {np.mean(v):+.3f} (n={len(v)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
