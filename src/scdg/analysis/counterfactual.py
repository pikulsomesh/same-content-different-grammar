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


# Capacity arm (prereg section 5, secondary, compute-permitting): the H1b comparison (verb-final vs identity, UN
# English) with an ~40M-parameter model, in an arm named ``un-<size>mb-<params>m`` (e.g. ``un-50mb-40m``). It is never
# pooled with the 10M H1b arms (those match ``^un-\d+mb$`` exactly); it is reported beside the 10M result at the
# same data size.
CAPACITY_ARM_RE = r"^(un-\d+mb)-(\d+)m$"


def capacity_effects(runs: pd.DataFrame, tokenizer: str = "bpe", level: float = 0.95) -> pd.DataFrame:
    """Variant minus identity in each capacity arm, beside the same contrast in the 10M arm of that data size."""
    cols = ["arm", "size_arm", "params_label", "variant", "n_params", "n_seeds", "d", "lo", "hi",
            "n_seeds_10m", "d_10m", "lo_10m", "hi_10m", "d_minus_10m"]
    m = runs["arm"].str.extract(CAPACITY_ARM_RE)
    cap = runs[m[0].notna() & (runs["tokenizer"] == tokenizer) & (runs["base"] == "eng")].assign(
        size_arm=m[0], params_label=m[1])
    rows = []
    for (arm, size_arm, label), g in cap.groupby(["arm", "size_arm", "params_label"]):
        ident = g[g["variant"] == IDENTITY]
        small = runs[(runs["arm"] == size_arm) & (runs["tokenizer"] == tokenizer) & (runs["base"] == "eng")]
        small_ident = small[small["variant"] == IDENTITY]
        for variant, gv in g[g["variant"].notna() & (g["variant"] != IDENTITY)].groupby("variant"):
            if ident.empty:
                continue
            d, lo, hi, _ = welch_diff(gv["mean_log2_bits"], ident["mean_log2_bits"], level)
            sv = small[small["variant"] == variant]
            d10, lo10, hi10 = (welch_diff(sv["mean_log2_bits"], small_ident["mean_log2_bits"], level)[:3]
                               if len(sv) and len(small_ident) else (np.nan, np.nan, np.nan))
            rows.append(dict(arm=arm, size_arm=size_arm, params_label=f"{label}M", variant=variant,
                             n_params=float(g["n_params"].mean()) if "n_params" in g else np.nan,
                             n_seeds=int(min(gv["seed"].nunique(), ident["seed"].nunique())), d=d, lo=lo, hi=hi,
                             n_seeds_10m=int(min(sv["seed"].nunique(), small_ident["seed"].nunique())) if len(sv) else 0,
                             d_10m=d10, lo_10m=lo10, hi_10m=hi10, d_minus_10m=d - d10))
    return pd.DataFrame(rows, columns=cols)
