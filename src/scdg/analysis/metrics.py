"""Seed confidence intervals, rankings and seed-averaged learning curves.

Per-run quantities (final surprisal, normalized learning-curve area) are computed in
:mod:`scdg.analysis.load`. A language's *ranking value* is its mean over held-out
verses of log2 bits (prereg section 6), averaged over seeds where stated.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

GROUP = ["arm", "tokenizer", "lang"]
RANK_VALUE = "mean_log2_bits"


def seed_ci(values, level: float = 0.95) -> tuple[float, float, float, float]:
    """Mean, standard deviation and a Student-t confidence interval across seeds."""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    n = len(v)
    if n == 0:
        return (np.nan,) * 4
    m = v.mean()
    if n == 1:
        return m, np.nan, np.nan, np.nan
    sd = v.std(ddof=1)
    half = stats.t.ppf(0.5 + level / 2, n - 1) * sd / np.sqrt(n)
    return m, sd, m - half, m + half


def seed_summary(runs: pd.DataFrame, value: str, level: float = 0.95) -> pd.DataFrame:
    """Seed mean and confidence interval of ``value`` for each arm, tokenizer and language."""
    rows = []
    for key, g in runs.groupby(GROUP, sort=True):
        m, sd, lo, hi = seed_ci(g[value].to_numpy(), level)
        rows.append(dict(zip(GROUP, key), metric=value, n_seeds=g["seed"].nunique(), mean=m, sd=sd, ci_lo=lo, ci_hi=hi))
    return pd.DataFrame(rows)


def rankings(runs: pd.DataFrame, value: str = RANK_VALUE, n_boot: int = 2000, level: float = 0.95,
             rng: int | np.random.Generator = 0) -> pd.DataFrame:
    """Rank languages within each arm and tokenizer (1 = fewest bits = learned best).

    Rank intervals come from a seed bootstrap: each language's seeds are resampled with
    replacement, seed means re-ranked, and the central ``level`` share of ranks reported.
    With 3 seeds this is coarse and reflects seed noise only.
    """
    rng = np.random.default_rng(rng)
    out = []
    for (arm, tok), g in runs.groupby(["arm", "tokenizer"], sort=True):
        langs = sorted(g["lang"].unique())
        per_lang = [g.loc[g["lang"] == l, value].to_numpy(dtype=float) for l in langs]
        means = np.array([v.mean() for v in per_lang])
        point = stats.rankdata(means, method="average")
        boot = np.empty((n_boot, len(langs)))
        for b in range(n_boot):
            boot[b] = stats.rankdata([rng.choice(v, size=len(v)).mean() for v in per_lang], method="average")
        a = (1 - level) / 2
        lo, hi = np.quantile(boot, [a, 1 - a], axis=0)
        for i, l in enumerate(langs):
            out.append(dict(arm=arm, tokenizer=tok, lang=l, metric=value, mean=means[i], rank=point[i],
                            rank_lo=lo[i], rank_hi=hi[i]))
    return pd.DataFrame(out).sort_values(["arm", "tokenizer", "rank"]).reset_index(drop=True)


def mean_curves(curves: pd.DataFrame, y: str = "mean_item_bits") -> pd.DataFrame:
    """Seed-averaged learning curves (one row per arm, tokenizer, language and checkpoint)."""
    return (curves.groupby(GROUP + ["frac"], sort=True)
            .agg(y=(y, "mean"), y_sd=(y, "std"), n_seeds=("seed", "nunique")).reset_index())
