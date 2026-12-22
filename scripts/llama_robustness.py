"""Exploratory: does the language ranking survive a change of architecture? (prereg §2, §5: exploratory.)

Compares the Llama-style runs (results/bible-llama/, BPE, seed 0) with the GPT-2 Bible runs
(results/bible/, BPE) on the same held-out verses. The measure is the paper's: mean log2 bits per
verse. Reads committed results only; languages without a finished Llama run are listed and skipped.

    python scripts/llama_robustness.py [--csv build/llama_robustness.csv] [--latex]
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
SESOI = 0.07  # prereg-v1, log2 bits per verse


def verse_bits(run: Path) -> dict[str, float]:
    with (run / "verse_bits.tsv").open() as f:
        return {r["verse_id"]: float(r["bits"]) for r in csv.DictReader(f, delimiter="\t")}


def meta(run: Path) -> dict:
    return json.loads((run / "meta.json").read_text())


def mean_log2(bits: dict[str, float]) -> float:
    return st.mean(math.log2(x) for x in bits.values())


def ranks(x: list[float]) -> list[int]:
    order = sorted(range(len(x)), key=x.__getitem__)  # no ties in real-valued scores
    out = [0] * len(x)
    for rank, i in enumerate(order, 1):
        out[i] = rank
    return out


def spearman(x: list[float], y: list[float]) -> float:
    return st.correlation(ranks(x), ranks(y))


def compare(lang: str) -> dict | None:
    llama = RES / "bible-llama" / lang / "bpe" / "seed0"
    if not (llama / "verse_bits.tsv").exists():
        return None
    runs = sorted(p.parent for p in (RES / "bible" / lang / "bpe").glob("seed*/verse_bits.tsv"))
    seeds = [verse_bits(p) for p in runs]
    new = verse_bits(llama)
    m_new = meta(llama)
    for run, old in zip(runs, seeds):
        m_old = meta(run)
        same = ("test_verses", "test_tokens", "test_bytes", "train_tokens", "total_steps")
        if old.keys() != new.keys() or any(m_old[k] != m_new[k] for k in same):
            raise SystemExit(f"{lang}: {run} and {llama} did not use the same data or schedule")
    per_seed = [mean_log2(s) for s in seeds]
    gpt2 = st.mean(per_seed)
    seed0 = per_seed[[p.name for p in runs].index("seed0")]
    llm = mean_log2(new)
    return {
        "lang": lang,
        "gpt2": gpt2,
        "gpt2_seeds": len(seeds),
        "gpt2_seed_sd": st.stdev(per_seed) if len(per_seed) > 1 else float("nan"),
        "llama": llm,
        "diff": llm - gpt2,
        "diff_seed0": llm - seed0,
        "total_ratio": sum(new.values()) / st.mean(sum(s.values()) for s in seeds),
        "gpt2_params": meta(runs[0])["params"],
        "llama_params": m_new["params"],
    }


def summarize(rows: list[dict]) -> dict:
    old = [r["gpt2"] for r in rows]
    new = [r["llama"] for r in rows]
    diff = [r["diff"] for r in rows]
    pairs = list(itertools.combinations(range(len(rows)), 2))
    swapped = [(rows[i]["lang"], rows[j]["lang"]) for i, j in pairs if (old[i] - old[j]) * (new[i] - new[j]) < 0]
    big = [(i, j) for i, j in pairs if abs(old[i] - old[j]) > SESOI]
    return {
        "n": len(rows),
        "spearman": spearman(old, new),
        "spearman_seed0": spearman([r["llama"] - r["diff_seed0"] for r in rows], new),
        "pearson": st.correlation(old, new),
        "swapped_pairs": swapped,
        "n_pairs": len(pairs),
        "pairs_over_sesoi": len(big),
        "diff_mean": st.mean(diff),
        "diff_min": min(diff),
        "diff_max": max(diff),
        "max_gap_change": max(diff) - min(diff),
        "gpt2_range": max(old) - min(old),
    }


def latex(rows: list[dict], names: dict[str, str]) -> str:
    old, new = ranks([r["gpt2"] for r in rows]), ranks([r["llama"] for r in rows])
    body = [
        f"  {names[r['lang']]} & {r['gpt2']:.3f} & {a} & {r['llama']:.3f} & {b} & ${r['diff']:+.3f}$ \\\\"
        for r, a, b in sorted(zip(rows, old, new), key=lambda t: t[1])
    ]
    return "\n".join(
        [
            r"\begin{tabular}{lrrrrr}",
            r"  \toprule",
            r"  & \multicolumn{2}{c}{GPT-2} & \multicolumn{2}{c}{Llama-style} & \\",
            r"  Language & $\lb$ bits & rank & $\lb$ bits & rank & difference \\",
            r"  \midrule",
            *body,
            r"  \bottomrule",
            r"\end{tabular}",
        ]
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", type=Path, help="write the per-language table here")
    ap.add_argument("--latex", action="store_true", help="also print the paper table")
    args = ap.parse_args()

    with (ROOT / "data" / "bible" / "robustness12.csv").open() as f:
        names = {r["lang"]: r["language"].split(" (")[0] for r in csv.DictReader(f)}
    found = {lang: compare(lang) for lang in names}
    rows = [r for r in found.values() if r]
    missing = [lang for lang, r in found.items() if not r]

    print(f"{'lang':5}{'GPT-2':>8}{'seed SD':>9}{'Llama':>8}{'diff':>8}{'diff s0':>9}{'ratio':>7}")
    for r in sorted(rows, key=lambda r: r["gpt2"]):
        print(
            f"{r['lang']:5}{r['gpt2']:8.3f}{r['gpt2_seed_sd']:9.4f}{r['llama']:8.3f}"
            f"{r['diff']:+8.3f}{r['diff_seed0']:+9.3f}{r['total_ratio']:7.3f}"
        )
    for key, value in summarize(rows).items():
        print(f"{key}: {value}")
    print(f"parameters: GPT-2 {rows[0]['gpt2_params']:,}, Llama-style {rows[0]['llama_params']:,}")
    print(f"missing Llama runs: {', '.join(missing) or 'none'}")

    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    if args.latex:
        print(latex(rows, names))


if __name__ == "__main__":
    main()
