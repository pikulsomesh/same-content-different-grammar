"""Decision-gate checks, exactly as in ``prereg/PREREGISTRATION.md`` section 6.

A *ranking* orders languages by mean held-out log2 bits per verse (averaged over verses,
and over seeds where stated). The gate output is accepted as is.

| Check | Computation | Pass |
| G1a seed stability      | Spearman rho for each pair of seeds (3 pairs) under tokenizer A and B; minimum of the 6 | min >= 0.90 |
| G1b tokenizer agreement | Spearman rho of seed-averaged rankings under A vs B                                    | reported, not a gate |
| G2 scale stability      | Spearman rho of seed-averaged UN rankings at 5 MB vs 500 MB (6 languages, gate); OpenSubtitles 5 MB vs S_max (10 languages) reported beside it; each with a seed-bootstrap distribution | rho >= 0.80 |
| G3 translation noise    | between-translation variance / (between-translation + between-language variance), using extra translations for about 8 languages | share < 0.20 |

Outcomes: all pass -> no large-scale generation; only G2 fails -> synthetic data for about 20
languages; G1a or G3 fails -> the full 50-language synthetic corpus.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from .metrics import RANK_VALUE

THRESHOLDS = {"G1a": 0.90, "G2": 0.80, "G3": 0.20}
PRIMARY_TOK, CONTROL_TOK = "bpe", "byte"
G2_PRIMARY = ("un-5mb", "un-500mb")
G2_SECONDARY = ("os-5mb", "os-smax")
XT_ARM = "bible-xt"

OUTCOMES = {
    "all_pass": "No large-scale generation. Paper = Bible arm + scale arm + Bible counterfactual arm.",
    "only_G2_fails": "Generate synthetic data for about 20 languages, prioritizing verb-final and agglutinative ones.",
    "G1a_or_G3_fails": "Generate the full 50-language synthetic corpus.",
}


def _natural(runs: pd.DataFrame) -> pd.Series:
    return runs["variant"].isna() if "variant" in runs else pd.Series(True, index=runs.index)


def _rho(a: pd.Series, b: pd.Series) -> float:
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    if len(j) < 3:
        return float("nan")
    return float(stats.spearmanr(j.iloc[:, 0], j.iloc[:, 1]).statistic)


def g1(runs: pd.DataFrame, arm: str = "bible") -> list[dict]:
    d = runs[(runs["arm"] == arm) & _natural(runs)]
    pairs = {}
    for tok in (PRIMARY_TOK, CONTROL_TOK):
        w = d[d["tokenizer"] == tok].pivot(index="lang", columns="seed", values=RANK_VALUE)
        for a, b in combinations(sorted(w.columns), 2):
            pairs[f"{tok}: seed {a} vs {b}"] = _rho(w[a], w[b])
    vals = [v for v in pairs.values() if np.isfinite(v)]
    g1a = dict(gate="G1a", question="Bible rankings stable across seeds", threshold=THRESHOLDS["G1a"],
               statistic="minimum Spearman rho over seed pairs, both tokenizers", components=pairs,
               n_langs=int(d["lang"].nunique()))
    expected = 6
    if len(vals) < expected:
        g1a.update(status=f"incomplete: {len(vals)} of {expected} seed pairs available", value=min(vals) if vals else None,
                   passed=None)
    else:
        g1a.update(status="ok", value=min(vals), passed=bool(min(vals) >= THRESHOLDS["G1a"]))
    m = d.groupby(["tokenizer", "lang"])[RANK_VALUE].mean().unstack(0)
    rho = _rho(m[PRIMARY_TOK], m[CONTROL_TOK]) if PRIMARY_TOK in m and CONTROL_TOK in m else None
    g1b = dict(gate="G1b", question="Rankings agree across tokenizers (reported, not a gate)",
               statistic="Spearman rho of seed-averaged rankings, A vs B", value=rho, threshold=None, passed=None,
               status="ok" if rho is not None else "no data", reported_only=True)
    return [g1a, g1b]


def _scale_rho(runs, small, large, tok, n_boot, rng):
    nat = _natural(runs)
    a = runs[(runs["arm"] == small) & (runs["tokenizer"] == tok) & nat]
    b = runs[(runs["arm"] == large) & (runs["tokenizer"] == tok) & nat]
    if a.empty or b.empty:
        return None
    provisional = a["seed"].nunique() < 2 or b["seed"].nunique() < 2
    if provisional:
        # Prereg PR 30: while one size has only seed 0, compare seed-0 rankings at both sizes, no seed CI.
        a, b = a[a["seed"] == 0], b[b["seed"] == 0]
    ma, mb = a.groupby("lang")[RANK_VALUE].mean(), b.groupby("lang")[RANK_VALUE].mean()
    rho = _rho(ma, mb)
    langs = sorted(set(ma.index) & set(mb.index))
    n = len(langs)
    if provisional:
        return dict(pair=f"{small} vs {large}", n_langs=n, rho=rho, provisional=True,
                    note="seed 0 only at one size: seed-0 rankings compared, no seed interval",
                    boot_median=None, boot_ci=None, boot_p_pass=None,
                    one_adjacent_swap=1 - 12 / (n * (n * n - 1)) if n > 1 else None)
    va = {l: a.loc[a["lang"] == l, RANK_VALUE].to_numpy() for l in langs}
    vb = {l: b.loc[b["lang"] == l, RANK_VALUE].to_numpy() for l in langs}
    boot = []
    for _ in range(n_boot):
        sa = pd.Series({l: rng.choice(va[l], len(va[l])).mean() for l in langs})
        sb = pd.Series({l: rng.choice(vb[l], len(vb[l])).mean() for l in langs})
        boot.append(_rho(sa, sb))
    boot = np.array(boot)
    return dict(pair=f"{small} vs {large}", n_langs=n, rho=rho, provisional=False,
                boot_median=float(np.nanmedian(boot)), boot_ci=[float(x) for x in np.nanquantile(boot, [0.025, 0.975])],
                boot_p_pass=float(np.nanmean(boot >= THRESHOLDS["G2"])),
                one_adjacent_swap=1 - 12 / (n * (n * n - 1)) if n > 1 else None)


def g2(runs: pd.DataFrame, n_boot: int = 2000, rng: int = 0) -> dict:
    rng = np.random.default_rng(rng)
    prim = _scale_rho(runs, *G2_PRIMARY, PRIMARY_TOK, n_boot, rng)
    sec = _scale_rho(runs, *G2_SECONDARY, PRIMARY_TOK, n_boot, rng)
    out = dict(gate="G2", question="UN rankings at 5 MB match rankings at 500 MB", threshold=THRESHOLDS["G2"],
               statistic=f"Spearman rho of seed-averaged rankings, {G2_PRIMARY[0]} vs {G2_PRIMARY[1]} (UN six)",
               primary=prim, secondary_opensubtitles=sec)
    if prim is None:
        out.update(status=f"incomplete: no {G2_PRIMARY[0]} / {G2_PRIMARY[1]} runs", value=None, passed=None)
    else:
        out.update(status="provisional (seed 0 only at one size)" if prim["provisional"] else "ok", value=prim["rho"],
                   passed=bool(prim["rho"] >= THRESHOLDS["G2"]), n_langs=prim["n_langs"], provisional=prim["provisional"])
    return out


def g3(runs: pd.DataFrame, languages: pd.DataFrame, arm: str = "bible") -> dict:
    out = dict(gate="G3", question="Translation noise is small relative to language differences",
               threshold=THRESHOLDS["G3"],
               statistic="between-translation variance / (between-translation + between-language variance)")
    base = runs[(runs["arm"] == arm) & (runs["tokenizer"] == PRIMARY_TOK) & _natural(runs)].groupby("lang")[RANK_VALUE].mean()
    xt = runs[(runs["arm"] == XT_ARM) & (runs["tokenizer"] == PRIMARY_TOK)].copy()
    if base.empty:
        out.update(status="no Bible runs", value=None, passed=None)
    elif xt.empty:
        out.update(status=f"incomplete: no extra-translation runs in {XT_ARM}/", value=None, passed=None)
    else:
        xt["base"] = xt["lang"].str.split("__").str[0]
        xm = xt.groupby(["base", "lang"])[RANK_VALUE].mean()
        within = {}
        for b, g in xm.groupby(level=0):
            if b in base.index:
                vals = np.append(g.to_numpy(), base[b])
                within[b] = float(np.var(vals, ddof=1))
        v_tr = float(np.mean(list(within.values()))) if within else np.nan
        v_lang = float(np.var(base.to_numpy(), ddof=1))
        share = v_tr / (v_tr + v_lang)
        out.update(status="ok", value=share, passed=bool(share < THRESHOLDS["G3"]), n_langs_with_extra=len(within),
                   var_between_translation=v_tr, var_between_language=v_lang, per_language_variance=within)
    # The brief's original version, still reported: share of variance explained by the style covariate.
    if "translation_style" in languages and not base.empty:
        m = base.rename("y").reset_index().merge(languages[["lang", "translation_style"]], on="lang").dropna()
        if m["translation_style"].nunique() > 1:
            out["brief_style_eta2"] = float(smf.ols("y ~ C(translation_style)", m).fit().rsquared)
    return out


def decide(checks: list[dict]) -> dict:
    by = {c["gate"]: c for c in checks}
    status = {g: by.get(g, {}).get("passed") for g in ("G1a", "G2", "G3")}
    missing = [g for g, v in status.items() if v is None]
    if status["G1a"] is False or status["G3"] is False:
        key = "G1a_or_G3_fails"
    elif missing:
        return dict(outcome="incomplete", missing=missing, action="The gate cannot be decided until every check has its inputs.")
    elif status["G2"] is False:
        key = "only_G2_fails"
    else:
        key = "all_pass"
    return dict(outcome=key, action=OUTCOMES[key], missing=missing)


def run_gates(runs: pd.DataFrame, languages: pd.DataFrame, n_boot: int = 2000) -> dict:
    checks = [*g1(runs), g2(runs, n_boot=n_boot), g3(runs, languages)]
    return dict(checks=checks, decision=decide(checks))
