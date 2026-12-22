#!/usr/bin/env python3
"""Provisional G3 (translation noise) from the runs committed so far, and how far it is from flipping.

Not a gate decision: the registered gate is computed once by scripts/analyze.py when every input exists
(prereg §6). This script only answers "is G3 heading for a fail, and could the missing runs change that?",
so the synthetic phase (docs/synthetic-g3-plan.md) can be prepared in time.

It reuses scdg.analysis.gates.g3 unchanged and adds one bound: the share if every registered G3 language that
has no extra-translation run yet scored exactly like its main translation (difference 0). Missing languages can
only add translation variance, so if that bound already fails, G3 fails whatever they score, up to seed noise in
the languages that are still short of seeds (reported as the margin).

    python scripts/g3_projection.py            # markdown summary
    python scripts/g3_projection.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from scdg.analysis import gates
from scdg.analysis import languages as languages_mod
from scdg.analysis.pipeline import load_results


def project(results: Path = REPO / "results", repo: Path = REPO) -> dict:
    runs = load_results(results).registered().runs
    extras_csv = repo / "data/bible/extras.csv"
    if extras_csv.exists():  # same-text script controls are not part of the sample (as in pipeline.run)
        ex = set(pd.read_csv(extras_csv, dtype=str)["lang"].dropna())
        runs = runs[~((runs["arm"] == "bible") & runs["lang"].isin(ex))]
    langs = languages_mod.build(repo, byte_premium="published")
    expected = gates.registered_sample(repo)["G3"]
    out = gates.g3(runs, langs, expected_langs=expected)
    out.pop("languages_used", None)
    if out.get("value") is None:
        return {"g3": out}

    within = out["per_language_variance"]  # var of (extra, main) means = d^2 / 2 per language
    missing = sorted(set(expected) - set(within))
    v_seed = out["var_seed_in_means"]
    nat = runs[(runs["arm"] == "bible") & (runs["tokenizer"] == gates.PRIMARY_TOK) & runs["variant"].isna()]
    v_lang_raw = float(np.var(nat.groupby("lang")[gates.RANK_VALUE].mean().to_numpy(), ddof=1))

    def share(w: float) -> float:
        v_tr = max(0.0, w - v_seed)
        v_lang = max(0.0, v_lang_raw - v_tr - v_seed)
        return v_tr / (v_tr + v_lang) if (v_tr + v_lang) > 0 else float("nan")

    n = len(expected)
    w_zero = sum(within.values()) / n  # missing languages contribute 0 translation variance
    # Largest mean within-variance that still passes: share(w) < T  <=>  w - v_seed < T * (v_lang_raw - v_seed)
    t = gates.THRESHOLDS["G3"]
    w_pass_max = t * (v_lang_raw - v_seed) + v_seed
    xt = runs[(runs["arm"] == gates.XT_ARM) & (runs["tokenizer"] == gates.PRIMARY_TOK)]
    seeds = xt.assign(base=xt["lang"].str.split("__").str[0]).groupby("base")["seed"].nunique().to_dict()
    diffs = {}
    base = nat.groupby("lang")[gates.RANK_VALUE].mean()
    for lang, m in xt.groupby("lang")[gates.RANK_VALUE].mean().items():
        b = lang.split("__")[0]
        diffs[b] = round(float(m - base.get(b, np.nan)), 4)
    return {
        "g3": out,
        "provisional_share": out["value"],
        "languages_in": sorted(within),
        "seeds_per_language": seeds,
        "extra_minus_main_log2_bits": diffs,
        "languages_missing": missing,
        "share_if_missing_identical": share(w_zero),
        "fails_whatever_missing_score": bool(share(w_zero) >= t),
        "margin_sum_d2_half": round(n * w_pass_max - sum(within.values()), 6),
        "note": ("margin_sum_d2_half < 0 means the languages already in exceed the pass budget: G3 fails unless "
                 "their seed means move by more than the margin (sum over languages of d^2/2, log2 bits^2)."),
        "between_language_sd": round(v_lang_raw ** 0.5, 4),
    }


def markdown(p: dict) -> str:
    g = p["g3"]
    if "provisional_share" not in p:
        return f"G3: {g.get('status')}"
    lines = [
        f"**Provisional G3 share: {p['provisional_share']:.3f}** (threshold < {gates.THRESHOLDS['G3']}; {g['status']})",
        "",
        "| language | seeds | extra − main (log2 bits) |",
        "|---|---|---|",
        *[f"| {k} | {p['seeds_per_language'].get(k, 0)} | {v:+.4f} |" for k, v in p["extra_minus_main_log2_bits"].items()],
        "",
        f"- Between-language SD of mean log2 bits (Bible arm, BPE): {p['between_language_sd']}",
        f"- Missing languages: {', '.join(p['languages_missing']) or 'none'}",
        f"- Share if every missing language scores exactly like its main translation: "
        f"{p['share_if_missing_identical']:.3f} -> "
        f"{'FAILS regardless of the missing runs' if p['fails_whatever_missing_score'] else 'could still pass'}",
        f"- Margin (sum of d²/2 left before failing): {p['margin_sum_d2_half']}",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(REPO / "results"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    p = project(Path(a.results))
    print(json.dumps(p, indent=1, default=str) if a.json else markdown(p))


if __name__ == "__main__":
    main()
