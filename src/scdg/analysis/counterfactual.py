"""Descriptive counterfactual effects for figures and tables (the registered H4 test is in confirmatory.R).

Each variant ``<base>__<variant>`` in ``bible-cf`` is compared with its parse-and-relinearize
identity control ``<base>__identity`` (prereg issue 11). If no identity control exists the
unmodified base run in ``bible`` is used and the row is marked ``control = "raw base"``.
Differences are on log2 bits (x100 is roughly percent) and on normalized learning-curve area,
with Welch t intervals over seeds.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .export import IDENTITY, transform_class


def welch_diff(a, b, level: float = 0.95) -> tuple[float, float, float, float]:
    """Difference of means a - b with a Welch t interval and two-sided p-value."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    diff = a.mean() - b.mean()
    if len(a) < 2 or len(b) < 2:
        return diff, np.nan, np.nan, np.nan
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = np.sqrt(va + vb)
    if se == 0:
        return diff, diff, diff, 0.0 if diff != 0 else 1.0
    dof = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    half = stats.t.ppf(0.5 + level / 2, dof) * se
    return diff, diff - half, diff + half, float(2 * stats.t.sf(abs(diff) / se, dof))


def effects(runs: pd.DataFrame, arm: str = "bible", level: float = 0.95) -> pd.DataFrame:
    """``runs`` is the run table from :func:`scdg.analysis.load.load_results` (with base/variant columns)."""
    cf = runs[runs["variant"].notna() & runs["arm"].isin([arm, f"{arm}-cf"])]
    rows = []
    for (tok, base, variant), g in cf.groupby(["tokenizer", "base", "variant"]):
        if variant == IDENTITY:
            continue
        ctrl = cf[(cf["tokenizer"] == tok) & (cf["base"] == base) & (cf["variant"] == IDENTITY)]
        control = "identity"
        if ctrl.empty:
            ctrl = runs[(runs["arm"] == arm) & (runs["tokenizer"] == tok) & (runs["lang"] == base)]
            control = "raw base"
        if ctrl.empty:
            continue
        cls = transform_class(base, variant)
        row = dict(tokenizer=tok, base=base, variant=variant, cls=cls, control=control, n_seeds=g["seed"].nunique())
        for m in ("mean_log2_bits", "auc_norm"):
            d, lo, hi, p = welch_diff(g[m], ctrl[m], level)
            row.update({f"d_{m}": d, f"d_{m}_lo": lo, f"d_{m}_hi": hi, f"p_{m}": p})
        rows.append(row)
    return pd.DataFrame(rows)
