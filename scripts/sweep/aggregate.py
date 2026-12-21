"""Summarize a sweep stage and rank grid points by the pre-stated pooled rule.

Reads ``results/sweep/<stage>/<run>/<lang>-<tokenizer>-s<seed>/{curve.jsonl,meta.json,point.json}``
and writes ``results/sweep/<stage>/summary.csv`` and ``summary.md``.

**Selection rule (fixed before any pilot ran).** For each language, a run's dev score is its *final*
dev bits per verse (end of the cosine schedule, which is what a reported run uses; never an early-stopped
checkpoint). Each score is divided by the best score any grid point reached in that language, and the
pooled score is the mean over languages of log2 of that ratio (0 = best in every language). The point with
the lowest pooled score wins; a point missing any language is not eligible. Ties within 0.002 (0.14%)
go to the cheaper point (fewer parameters, then fewer epochs).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path


def load_runs(stage_dir: Path, curves=None) -> list[dict]:
    rows = []
    for curve in curves if curves is not None else sorted(stage_dir.glob("*/*/curve.jsonl")):
        d = curve.parent
        recs = [json.loads(x) for x in curve.read_text().splitlines() if x.strip()]
        meta = json.loads((d / "meta.json").read_text())
        point = json.loads((d / "point.json").read_text()) if (d / "point.json").exists() else {}
        if not recs or recs[-1]["step"] != meta["total_steps"]:
            continue  # unfinished or failed run
        rows.append(
            {
                "run": d.parent.name,
                "lang": meta["language"],
                "tokenizer": meta["tokenizer"],
                "seed": meta["seed"],
                "point": point,
                "params": meta["params"],
                "epochs": meta["config"]["train"]["epochs"],
                "total_steps": meta["total_steps"],
                "final": recs[-1]["test_bits_per_verse"],
                "best": min(r["test_bits_per_verse"] for r in recs),
                "best_epoch": min(recs, key=lambda r: r["test_bits_per_verse"])["epoch"],
                "train_loss": recs[-1]["train_loss"],
                "minutes": recs[-1]["elapsed_s"] / 60,
            }
        )
    return rows


def rank(rows: list[dict]) -> list[dict]:
    by_lang = defaultdict(list)
    for r in rows:
        by_lang[(r["lang"], r["tokenizer"])].append(r)
    best = {k: min(x["final"] for x in v) for k, v in by_lang.items()}
    groups = defaultdict(list)
    for r in rows:
        groups[(r["run"], r["tokenizer"])].append(r)
    langs = sorted({r["lang"] for r in rows})
    out = []
    for (run, tok), rs in groups.items():
        per_lang = defaultdict(list)
        for r in rs:
            per_lang[r["lang"]].append(r["final"])
        means = {lang: sum(v) / len(v) for lang, v in per_lang.items()}
        complete = all(lang in means for lang in langs)
        score = sum(math.log2(means[l] / best[(l, tok)]) for l in langs if l in means) / len(langs)
        out.append(
            {
                "run": run,
                "tokenizer": tok,
                "point": json.dumps(rs[0]["point"], sort_keys=True),
                "params": rs[0]["params"],
                "epochs": rs[0]["epochs"],
                "pooled_log2_ratio": round(score, 5) if complete else None,
                **{f"{l}_final": round(means[l], 3) if l in means else None for l in langs},
                **{f"{l}_best_epoch": next((r["best_epoch"] for r in rs if r["lang"] == l), None) for l in langs},
                "minutes_mean": round(sum(r["minutes"] for r in rs) / len(rs), 1),
            }
        )
    out.sort(key=lambda r: (r["pooled_log2_ratio"] is None, r["pooled_log2_ratio"] or 0, r["params"], r["epochs"]))
    # tie-break: within 0.002 of the best, prefer the cheaper point
    eligible = [r for r in out if r["pooled_log2_ratio"] is not None]
    if eligible:
        top = eligible[0]["pooled_log2_ratio"]
        near = [r for r in eligible if r["pooled_log2_ratio"] - top <= 0.002]
        winner = min(near, key=lambda r: (r["params"], r["epochs"], r["pooled_log2_ratio"]))
        for r in out:
            r["winner"] = r is winner
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("stage", help="stage name, or an output name when --pool is given")
    p.add_argument("--root", default="results/sweep")
    p.add_argument("--pool", nargs="+", default=None, help="rank the union of these stages together")
    p.add_argument("--tokenizer", default=None, help="keep only this tokenizer")
    p.add_argument("--seed", type=int, default=None, help="keep only this seed (ranking uses one seed)")
    args = p.parse_args(argv)
    stage_dir = Path(args.root) / args.stage
    if args.pool:
        stage_dir.mkdir(parents=True, exist_ok=True)
        curves = [c for st in args.pool for c in sorted((Path(args.root) / st).glob("*/*/curve.jsonl"))]
        rows = load_runs(stage_dir, curves)
    else:
        rows = load_runs(stage_dir)
    if args.tokenizer:
        rows = [r for r in rows if r["tokenizer"] == args.tokenizer]
    if args.seed is not None:
        rows = [r for r in rows if r["seed"] == args.seed]
    # the same grid point can appear in several stages (identical run id): keep one copy per seed
    seen, unique = set(), []
    for r in rows:
        key = (r["run"], r["lang"], r["tokenizer"], r["seed"])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    rows = unique
    ranked = rank(rows)
    if not ranked:
        raise SystemExit(f"no finished runs under {stage_dir}")
    with open(stage_dir / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ranked[0]))
        w.writeheader()
        w.writerows(ranked)
    cols = list(ranked[0])
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in ranked]
    (stage_dir / "summary.md").write_text(
        f"# Sweep {args.stage}: {len(rows)} finished runs"
        + (f" pooled from {', '.join(args.pool)}" if args.pool else "")
        + "\n\nDev split: Mark (training books only). "
        "Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).\n\n"
        + "\n".join(lines)
        + "\n"
    )
    print("\n".join(lines[:12]))


if __name__ == "__main__":
    main()
