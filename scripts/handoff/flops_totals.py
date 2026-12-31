#!/usr/bin/env python3
"""Run counts, parameters, tokens seen and estimated training FLOPs per arm, from committed meta.json files.

    python scripts/handoff/flops_totals.py

FLOPs are the usual 6 x parameters x training tokens processed (epochs x train_tokens), a rough estimate that
ignores attention and evaluation passes. n-gram baselines (no meta params) are counted as runs only.
"""
import glob
import json
from collections import defaultdict

tot = defaultdict(lambda: {"runs": 0, "tokens": 0.0, "flops": 0.0, "params": set()})
for f in sorted(glob.glob("results/*/*/*/seed*/meta.json")):
    arm = f.split("/")[1]
    m = json.load(open(f))
    t = tot[arm]
    t["runs"] += 1
    p, n = m.get("params"), m.get("train_tokens")
    ep = ((m.get("config") or {}).get("train") or {}).get("epochs")
    if p and n and ep:
        t["tokens"] += n * ep
        t["flops"] += 6 * p * n * ep
        t["params"].add(p)
allf = 0.0
print("| arm | runs | params | training tokens processed | est. FLOPs |")
print("|---|---:|---|---:|---:|")
for arm, t in sorted(tot.items()):
    ps = sorted(t["params"])
    prange = f"{ps[0]/1e6:.2f}M-{ps[-1]/1e6:.2f}M" if ps else "-"
    print(f"| {arm} | {t['runs']} | {prange} | {t['tokens']:.3g} | {t['flops']:.2e} |")
    allf += t["flops"]
print(f"| total | {sum(t['runs'] for t in tot.values())} | | | {allf:.2e} |")
