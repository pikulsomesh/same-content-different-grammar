"""Decision-gate checks, exactly as in ``prereg/PREREGISTRATION.md`` section 6.

A *ranking* orders languages by mean held-out log2 bits per verse (averaged over verses,
and over seeds where stated). The gate output is accepted as is.

| Check | Computation | Pass |
| G1a seed stability      | Spearman rho for each pair of seeds (3 pairs) under tokenizer A and B; minimum of the 6 | min >= 0.90 |
| G1b tokenizer agreement | Spearman rho of seed-averaged rankings under A vs B                                    | reported, not a gate |
| G2 scale stability      | Spearman rho of seed-averaged UN rankings at 5 MB vs 500 MB (6 languages, gate); OpenSubtitles 5 MB vs S_max (10 languages) reported beside it; each with a seed-bootstrap distribution | rho >= 0.80 |
| G3 translation noise    | between-translation variance / (between-translation + between-language variance), as variance components (seed noise removed; the language component excludes the translation variance that single-translation means also carry), using extra translations for about 8 languages | share < 0.20 |

Outcomes: all pass -> no large-scale generation; only G2 fails -> synthetic data for about 20
languages; G1a or G3 fails -> the full 50-language synthetic corpus.
"""

from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from .metrics import RANK_VALUE

THRESHOLDS = {"G1a": 0.90, "G2": 0.80, "G3": 0.20}
PRIMARY_TOK, CONTROL_TOK = "bpe", "byte"
G2_PRIMARY = ("un-5mb", "un-500mb")
G2_SECONDARY = ("os-5mb", "os-smax")
UN_SIX = ("arb", "cmn", "eng", "fra", "rus", "spa")  # the G2 gate languages (prereg section 6)
XT_ARM = "bible-xt"
REGISTERED_SEEDS = 3  # seeds per language and tokenizer in the Bible arm and in G3 (prereg sections 3 and 6)
SELECTION_CSV = "data/bible/selection.csv"            # the 50-language sample (authoritative at prereg-v1)
EXTRA_TRANSLATIONS_CSV = "data/bible/extra_translations.csv"  # the 8 G3 languages


def registered_sample(repo: str | Path = ".") -> dict:
    """Languages each gate must have before it can be decided.

    G1a: every language of the Bible arm in data/bible/selection.csv (all 50; Esperanto is excluded only from the
    H1-H3 models, prereg section 2, and is trained in the Bible arm). G3: the 8 languages of
    data/bible/extra_translations.csv (``base_lang``)."""
    repo = Path(repo)
    sel = pd.read_csv(repo / SELECTION_CSV, dtype=str)
    xt = pd.read_csv(repo / EXTRA_TRANSLATIONS_CSV, dtype=str)
    return {"G1a": sorted(sel["lang"].dropna().unique()), "G3": sorted(xt["base_lang"].dropna().unique())}


def _incomplete(gate: dict, what: str, have: int, expected: int, missing: list) -> None:
    gate.update(status=f"incomplete: {have} of {expected} registered {what}", passed=None,
                missing_langs=sorted(missing))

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


def _seed_col(d: pd.DataFrame) -> str:
    # After the failed-run rule a replacement seed takes the failed run's slot, so seeds pair by slot.
    return "slot" if "slot" in d else "seed"


def g1(runs: pd.DataFrame, arm: str = "bible", expected_langs=None) -> list[dict]:
    """``expected_langs``: the registered sample (:func:`registered_sample`); G1a is incomplete until every one of
    them has all registered seeds under both tokenizers. None skips that check (unit tests only)."""
    d = runs[(runs["arm"] == arm) & _natural(runs)]
    pairs = {}
    for tok in (PRIMARY_TOK, CONTROL_TOK):
        w = d[d["tokenizer"] == tok].pivot(index="lang", columns=_seed_col(d), values=RANK_VALUE)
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
    if expected_langs is not None and g1a["status"] == "ok":
        expected = set(expected_langs)
        n_seed = d.groupby(["tokenizer", "lang"])[_seed_col(d)].nunique()
        complete = [set(n_seed.loc[tok][n_seed.loc[tok] >= REGISTERED_SEEDS].index) if tok in n_seed.index
                    else set() for tok in (PRIMARY_TOK, CONTROL_TOK)]
        have = expected & complete[0] & complete[1]
        g1a["n_langs_expected"] = len(expected)
        if have != expected:
            _incomplete(g1a, f"languages with {REGISTERED_SEEDS} seeds under both tokenizers", len(have),
                        len(expected), list(expected - have))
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
    # Seed-averaged rankings need every language at both sizes with all registered seeds; until then (e.g. UN
    # 500 MB at seed 0 only) seed-0 rankings are compared and the value is provisional (prereg section 6).
    n_min = min(a.groupby("lang")["seed"].nunique().min(), b.groupby("lang")["seed"].nunique().min())
    provisional = n_min < REGISTERED_SEEDS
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
    elif prim["n_langs"] < len(UN_SIX):
        # The gate is a rho over the six UN languages: a rho over fewer is not the registered statistic.
        out.update(status=f"incomplete: {prim['n_langs']} of {len(UN_SIX)} UN languages at both sizes", value=prim["rho"],
                   passed=None, n_langs=prim["n_langs"], provisional=prim["provisional"])
    else:
        out.update(status="provisional (seed 0 only at one size)" if prim["provisional"] else "ok", value=prim["rho"],
                   passed=bool(prim["rho"] >= THRESHOLDS["G2"]), n_langs=prim["n_langs"], provisional=prim["provisional"])
    return out


def g3(runs: pd.DataFrame, languages: pd.DataFrame, arm: str = "bible", expected_langs=None) -> dict:
    """``expected_langs``: the registered G3 languages (:func:`registered_sample`); the gate is incomplete until
    each has its extra translation (all registered seeds) and its main-arm runs. None skips that check."""
    out = dict(gate="G3", question="Translation noise is small relative to language differences",
               threshold=THRESHOLDS["G3"],
               statistic="between-translation variance / (between-translation + between-language variance)")
    nat = runs[(runs["arm"] == arm) & (runs["tokenizer"] == PRIMARY_TOK) & _natural(runs)]
    base = nat.groupby("lang")[RANK_VALUE].mean()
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
        # Variance components (method of moments). Each value is a mean over seeds, so it carries seed noise
        # (pooled within-translation seed variance / seeds per translation). The spread of the 50 single-translation
        # language means contains language, translation and seed variance; the between-language component is what
        # is left after removing the other two. The naive ratio (raw variances) is reported beside it.
        seed_var = pd.concat([nat, xt]).groupby("lang")[RANK_VALUE].var(ddof=1).dropna()
        n_seeds = pd.concat([nat, xt]).groupby("lang")["seed"].nunique()
        k = float(n_seeds.median()) if len(n_seeds) else 1.0
        v_seed = float(seed_var.mean() / k) if len(seed_var) else 0.0
        w_raw = float(np.mean(list(within.values()))) if within else np.nan
        v_lang_raw = float(np.var(base.to_numpy(), ddof=1))
        v_tr = max(0.0, w_raw - v_seed)
        v_lang = max(0.0, v_lang_raw - v_tr - v_seed)
        share = v_tr / (v_tr + v_lang) if (v_tr + v_lang) > 0 else np.nan
        years = languages.set_index("lang")["edition_year"] if "edition_year" in languages else pd.Series(dtype=float)
        out["languages_used"] = [dict(lang=b, extra_translations=sorted(xm.loc[b].index.tolist()),
                                      main_edition_year=None if pd.isna(years.get(b)) else int(years.get(b)))
                                 for b in sorted(within)]
        out.update(status="ok", value=share, passed=bool(share < THRESHOLDS["G3"]), n_langs_with_extra=len(within),
                   var_between_translation=v_tr, var_between_language=v_lang, var_seed_in_means=v_seed,
                   share_naive=w_raw / (w_raw + v_lang_raw),
                   per_language_variance=within)
        if expected_langs is not None:
            expected = set(expected_langs)
            n_seed = xt.groupby("base")["seed"].nunique()
            have = expected & set(within) & set(n_seed[n_seed >= REGISTERED_SEEDS].index)
            out["n_langs_expected"] = len(expected)
            if have != expected:
                _incomplete(out, f"G3 languages with an extra translation ({REGISTERED_SEEDS} seeds)", len(have),
                            len(expected), list(expected - have))
    # The brief's original version, still reported: share of variance explained by the style covariate.
    if "translation_style" in languages and not base.empty:
        m = base.rename("y").reset_index().merge(languages[["lang", "translation_style"]], on="lang").dropna()
        if m["translation_style"].nunique() > 1:
            out["brief_style_eta2"] = float(smf.ols("y ~ C(translation_style)", m).fit().rsquared)
    return out


def decide(checks: list[dict]) -> dict:
    by = {c["gate"]: c for c in checks}
    # A check whose inputs are incomplete cannot pass (or fail): it counts as missing whatever its value says.
    status = {g: None if str(by.get(g, {}).get("status", "")).startswith("incomplete") else by.get(g, {}).get("passed")
              for g in ("G1a", "G2", "G3")}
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


def _writing_residuals(y: pd.Series, languages: pd.DataFrame, terms: str) -> pd.Series:
    cols = ["lang", "log_bp", "script_type"] + (["space_separated"] if "space_separated" in terms else [])
    lt = languages.assign(log_bp=np.log(languages["byte_premium"].astype(float)))
    if "space_separated" in lt:
        lt["space_separated"] = pd.to_numeric(lt["space_separated"], errors="coerce").astype(float)
    d = y.rename("y").reset_index().rename(columns={"index": "lang"}).merge(lt[cols], on="lang").dropna()
    if len(d) < 4:
        return pd.Series(dtype=float)
    return pd.Series(smf.ols(f"y ~ {terms}", d).fit().resid.to_numpy(), index=d["lang"].to_numpy())


def residualized(runs: pd.DataFrame, languages: pd.DataFrame, arm: str = "bible") -> dict:
    """G1a and G2 on writing-residualized rankings (prereg PR 30; reported, not gating).

    Both gates are dominated by orthographic length, so each ranking is replaced by its residuals from the
    writing-system model, the registered H3 writing block (log byte premium + script type + space separation,
    prereg section 5 H3). The UN six get log byte premium only, since script type would leave Arabic and Chinese
    as singleton levels with zero residual; space separation enters there only if each of its levels has at least
    two of the compared languages (among the UN six only Chinese is unsegmented, so it is left out, and the
    terms used are reported).
    """
    out = {}
    if "byte_premium" not in languages or "script_type" not in languages:
        return dict(status="no byte premium or script type in the language table")
    d = runs[(runs["arm"] == arm) & _natural(runs)]
    pairs = {}
    has_space = "space_separated" in languages and languages["space_separated"].notna().any()
    g1_terms = "log_bp + C(script_type)" + (" + space_separated" if has_space else "")
    for tok in (PRIMARY_TOK, CONTROL_TOK):
        w = d[d["tokenizer"] == tok].pivot_table(index="lang", columns=_seed_col(d), values=RANK_VALUE)
        r = {k: _writing_residuals(w[k], languages, g1_terms) for k in w.columns}
        for a, b in combinations(sorted(w.columns), 2):
            pairs[f"{tok}: seed {a} vs {b}"] = _rho(r[a], r[b])
    vals = [v for v in pairs.values() if np.isfinite(v)]
    out["G1a"] = dict(value=min(vals) if vals else None, components=pairs, reported_only=True,
                      residualized_on="log byte premium + script type" + (" + space separation" if has_space else ""))
    nat = _natural(runs)
    ms = []
    for a in G2_PRIMARY:
        x = runs[(runs["arm"] == a) & (runs["tokenizer"] == PRIMARY_TOK) & nat]
        ms.append(x.groupby("lang")[RANK_VALUE].mean())
    if all(len(m) for m in ms):
        g2_terms, on = "log_bp", "log byte premium"
        if has_space:
            common = set(ms[0].index) & set(ms[1].index)
            ss = pd.to_numeric(languages.set_index("lang")["space_separated"], errors="coerce").reindex(sorted(common))
            counts = ss.dropna().value_counts()
            if len(counts) > 1 and counts.min() >= 2:
                g2_terms, on = "log_bp + space_separated", "log byte premium + space separation"
            else:
                on += " (space separation left out: a level with fewer than two languages)"
        r = [_writing_residuals(m, languages, g2_terms) for m in ms]
        out["G2"] = dict(value=_rho(*r), pair=" vs ".join(G2_PRIMARY), n_langs=int(len(set(r[0].index) & set(r[1].index))),
                         reported_only=True, residualized_on=on)
    else:
        out["G2"] = dict(value=None, status="no UN runs")
    return out


def baseline_agreement(runs: pd.DataFrame, arm: str = "bible") -> dict:
    """Spearman rho of the neural rankings against the n-gram compression baselines (reviewer C1)."""
    nat = _natural(runs)
    out = {}
    for barm in (f"{arm}-ngram-char", f"{arm}-ngram"):
        b = runs[(runs["arm"] == barm) & nat].groupby("lang")[RANK_VALUE].mean()
        if b.empty:
            continue
        for tok in (PRIMARY_TOK, CONTROL_TOK):
            n = runs[(runs["arm"] == arm) & (runs["tokenizer"] == tok) & nat].groupby("lang")[RANK_VALUE].mean()
            if not n.empty:
                out[f"{tok} vs {barm}"] = dict(rho=_rho(n, b), n_langs=int(len(set(n.index) & set(b.index))))
    return out


def architecture_agreement(runs: pd.DataFrame, arm: str = "bible", robust_arm: str = "bible-llama") -> dict:
    """Llama-style robustness (prereg section 2, exploratory): Spearman rho of the Llama-style ranking against the
    GPT-2 ranking of the same languages, seed means under each tokenizer the robustness arm was run with."""
    nat = _natural(runs)
    out = {}
    for tok in sorted(runs.loc[runs["arm"] == robust_arm, "tokenizer"].unique()):
        r = runs[(runs["arm"] == robust_arm) & (runs["tokenizer"] == tok) & nat].groupby("lang")[RANK_VALUE].mean()
        m = runs[(runs["arm"] == arm) & (runs["tokenizer"] == tok) & nat].groupby("lang")[RANK_VALUE].mean()
        if not r.empty and not m.empty:
            out[f"{robust_arm} vs {arm} ({tok})"] = dict(rho=_rho(r, m), n_langs=int(len(set(r.index) & set(m.index))))
    return out


def script_controls(extras: pd.DataFrame, runs: pd.DataFrame, arm: str = "bible") -> list[dict]:
    """Same-text script pairs (data/bible/extras.csv: ``uig-latn`` vs ``uig``, ``arb-latn`` vs ``arb``).

    The extras are not in the 50-language sample, so they enter no gate, ranking or model; they are compared with
    their same-text twin in bits per verse (seed means, final checkpoint). Bytes differ between scripts, bits per
    verse do not depend on the encoding."""
    out = []
    nat = runs[(runs["arm"] == arm) & _natural(runs)]
    for (lang, tok), g in extras.groupby(["lang", "tokenizer"], sort=True):
        twin = lang.split("-")[0]
        t = nat[(nat["lang"] == twin) & (nat["tokenizer"] == tok)]
        if t.empty:
            continue
        a, b = g["final_bits_per_item"].mean(), t["final_bits_per_item"].mean()
        out.append(dict(lang=lang, twin=twin, tokenizer=tok, n_seeds=int(g["seed"].nunique()),
                        bits_per_verse=float(a), twin_bits_per_verse=float(b), diff=float(a - b),
                        log2_ratio=float(np.log2(a / b))))
    return out


def run_gates(runs: pd.DataFrame, languages: pd.DataFrame, n_boot: int = 2000,
              extras: pd.DataFrame | None = None, registered: dict | None = None) -> dict:
    """``registered``: languages each gate needs (:func:`registered_sample`; the pipeline always passes it)."""
    registered = registered or {}
    checks = [*g1(runs, expected_langs=registered.get("G1a")), g2(runs, n_boot=n_boot),
              g3(runs, languages, expected_langs=registered.get("G3"))]
    return dict(checks=checks, decision=decide(checks), residualized=residualized(runs, languages),
                baseline_agreement=baseline_agreement(runs), architecture_agreement=architecture_agreement(runs),
                script_controls=script_controls(extras, runs) if extras is not None and len(extras) else [])
