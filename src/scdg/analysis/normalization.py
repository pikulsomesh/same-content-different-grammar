"""Exploratory: language rankings and the H1-H3 primary models under other cost normalizations.

Not registered. The prereg (section 4) fixes the outcome as log2 bits per held-out *verse*; this module asks
whether the conclusions survive if the same per-verse costs are divided by the verse's length in another unit:

    per_verse  log2(bits_v)                 the registered outcome (reference)
    per_char   log2(bits_v / chars_v)       Unicode code points of the processed test text
    per_word   log2(bits_v / words_v)       whitespace words; undefined (left out) where the language does not
                                            separate words with spaces (space_separated == 0)
    per_byte   log2(bits_v / bytes_v)       UTF-8 bytes

A run's value is the mean over its held-out verses, the same statistic as the registered ``mean_log2_bits``.
For per_verse that is exactly the confirmatory ranking value.

Unit counts come from, in order of preference:

1. ``units.csv`` (lang, item, chars, words, bytes) next to the language table, as written by the fake generator;
2. the processed test text ``data/processed/bible/<lang>/test.txt`` with ``test_ids.txt`` (exact per-verse counts);
3. ``data/bible/covariates.csv`` per-verse means over all aligned NT units (one constant per language, so the
   value is ``mean_log2_bits - log2(units per verse)``; an approximation, since the test books are a subset).

The source used for each language is reported. Outputs: ``tables/normalization_values.csv`` (seed means per
language and normalization), ``tables/normalization_rankings.csv``, ``tables/normalization_agreement.csv`` (rank
correlations against the confirmatory ranking, with language-bootstrap intervals) and, when R is available,
``normalization.json`` with H1, H2 and H3 primary refits per normalization (``normalization.R``).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from . import metrics
from .export import EXCLUDE_CONFIRMATORY, language_predictors

UNITS = ("chars", "words", "bytes")
NORMS = {"per_verse": None, "per_char": "chars", "per_word": "words", "per_byte": "bytes"}
REFERENCE = "per_verse"
LABELS = {"per_verse": "per verse (registered)", "per_char": "per character", "per_word": "per whitespace word",
          "per_byte": "per UTF-8 byte"}
COVARIATE_COLS = {"chars": "chars_per_verse", "words": "words_per_verse", "bytes": "bytes_per_verse"}
R_SCRIPT = Path(__file__).with_name("normalization.R")


# ---------------------------------------------------------------------------------------------- unit counts
def text_units(lines: list[str], space_separated: bool = True) -> pd.DataFrame:
    """Characters (code points), whitespace words and UTF-8 bytes of each line."""
    return pd.DataFrame({
        "chars": [len(t) for t in lines],
        "words": [len(t.split()) if space_separated else np.nan for t in lines],
        "bytes": [len(t.encode("utf-8")) for t in lines],
    }, dtype=float)


def _space_separated(langs: pd.DataFrame) -> dict[str, bool]:
    if "space_separated" not in langs:
        return {}
    s = pd.to_numeric(langs["space_separated"], errors="coerce")
    return {l: bool(v) for l, v in zip(langs["lang"], s) if v == v}


def unit_counts(items: pd.DataFrame, langs: pd.DataFrame, repo: str | Path = ".",
                units_csv: str | Path | None = None, processed: str | Path | None = None,
                bible_text: bool = True) -> pd.DataFrame:
    """Per (lang, item) unit counts for the languages in ``items``, with a ``units_source`` column."""
    repo = Path(repo)
    processed = Path(processed) if processed else repo / "data/processed/bible"
    spaced = _space_separated(langs)
    want = items[["lang", "item"]].drop_duplicates()
    parts = []
    given = None
    if units_csv is not None and Path(units_csv).exists():
        given = pd.read_csv(units_csv, dtype={"lang": str, "item": str})
    cov = None
    cov_p = repo / "data/bible/covariates.csv"
    # The NT-mean covariates describe Bible text: never a stand-in for another corpus (the synthetic arm reads its
    # own test text from data/processed/synth/<lang>/ or reports the units as missing).
    if cov_p.exists() and bible_text:
        cov = pd.read_csv(cov_p, dtype={"lang": str}).set_index("lang")
    for lang, g in want.groupby("lang", sort=True):
        ids = g["item"].astype(str)
        if given is not None and lang in set(given["lang"]):
            u = given[given["lang"] == lang].drop_duplicates("item").set_index("item")
            d = u.reindex(ids)[list(UNITS)].reset_index().rename(columns={"index": "item"})
            parts.append(d.assign(lang=lang, units_source="units.csv"))
            continue
        tdir = processed / lang
        if (tdir / "test.txt").exists() and (tdir / "test_ids.txt").exists():
            lines = (tdir / "test.txt").read_text(encoding="utf-8").split("\n")
            tids = [x.strip() for x in (tdir / "test_ids.txt").read_text(encoding="utf-8").split("\n") if x.strip()]
            u = text_units(lines[: len(tids)], spaced.get(lang, True))
            u.index = tids
            if set(ids) <= set(tids):
                d = u.reindex(ids).reset_index().rename(columns={"index": "item"})
                parts.append(d.assign(lang=lang, units_source="test text"))
                continue
        if cov is not None and lang in cov.index:
            row = cov.loc[lang]
            vals = {u: float(row[c]) for u, c in COVARIATE_COLS.items()}
            ok = bool(row.get("space_segmented", 1)) and spaced.get(lang, True)
            if not ok:
                vals["words"] = np.nan
            parts.append(pd.DataFrame({"item": ids.to_numpy(), **{u: vals[u] for u in UNITS}})
                         .assign(lang=lang, units_source="covariates.csv (NT means)"))
            continue
        parts.append(pd.DataFrame({"item": ids.to_numpy(), **{u: np.nan for u in UNITS}})
                     .assign(lang=lang, units_source="missing"))
    if not parts:
        return pd.DataFrame(columns=["lang", "item", *UNITS, "units_source"])
    out = pd.concat(parts, ignore_index=True)[["lang", "item", *UNITS, "units_source"]]
    for u in UNITS:
        out.loc[out[u] <= 0, u] = np.nan
    # A language that does not separate words has no whitespace-word count, whatever the source says.
    out.loc[out["lang"].map(lambda l: spaced.get(l, True) is False), "words"] = np.nan
    return out


# ---------------------------------------------------------------------------------------------- values and ranks
def normalized_items(items: pd.DataFrame, units: pd.DataFrame) -> pd.DataFrame:
    """Items with one ``y_<norm>`` column (log2 bits per unit) per normalization."""
    d = items.merge(units[["lang", "item", *UNITS]], on=["lang", "item"], how="left")
    for norm, unit in NORMS.items():
        d[f"y_{norm}"] = d["log2_bits"] if unit is None else d["log2_bits"] - np.log2(d[unit])
    return d


def run_values(nitems: pd.DataFrame) -> pd.DataFrame:
    """One row per run: mean over verses of each normalized outcome, plus pooled bits per unit (ratio of sums).

    A language with any missing unit count in a normalization gets NaN there (it is left out, not partly scored).
    """
    rows = []
    for key, g in nitems.groupby(["arm", "tokenizer", "lang", "seed"], sort=True):
        r = dict(zip(["arm", "tokenizer", "lang", "seed"], key))
        for norm, unit in NORMS.items():
            y = g[f"y_{norm}"]
            r[norm] = float(y.mean()) if y.notna().all() else np.nan
            r[f"pooled_{norm}"] = (float(g["bits"].sum() / g[unit].sum()) if unit and g[unit].notna().all()
                                   else float(g["bits"].mean()) if unit is None else np.nan)
        rows.append(r)
    return pd.DataFrame(rows)


def rankings(vals: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    out = []
    for norm in NORMS:
        v = vals[vals[norm].notna()]
        if v.empty:
            continue
        r = metrics.rankings(v, value=norm, n_boot=n_boot)
        out.append(r.assign(normalization=norm))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def _boot_rho(a: np.ndarray, b: np.ndarray, n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    n = len(a)
    if n < 4 or n_boot <= 0:
        return np.nan, np.nan
    bs = []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        if np.unique(a[i]).size > 1 and np.unique(b[i]).size > 1:
            bs.append(stats.spearmanr(a[i], b[i])[0])
    if not bs:
        return np.nan, np.nan
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return float(lo), float(hi)


def agreement(vals: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Rank agreement of every normalization with the registered per-verse ranking (seed means).

    Spearman rho with a language-bootstrap 95% interval, Kendall tau, the largest rank change (in ranks among the
    languages both orderings share) and the languages that move most. Pairs are computed on the languages the
    normalization covers, so per_word leaves out languages written without spaces.
    """
    rng = np.random.default_rng(seed)
    means = vals.groupby(["arm", "tokenizer", "lang"], as_index=False)[list(NORMS)].mean(numeric_only=True)
    rows = []
    for (arm, tok), g in means.groupby(["arm", "tokenizer"], sort=True):
        for norm in NORMS:
            if norm == REFERENCE:
                continue
            for other in [REFERENCE, *[n for n in NORMS if n not in (REFERENCE, norm)]]:
                if other != REFERENCE and list(NORMS).index(other) < list(NORMS).index(norm):
                    continue
                d = g[g[norm].notna() & g[other].notna()]
                if len(d) < 3:
                    rows.append(dict(arm=arm, tokenizer=tok, normalization=norm, against=other, n_langs=len(d)))
                    continue
                a, b = d[other].to_numpy(), d[norm].to_numpy()
                rho = float(stats.spearmanr(a, b)[0])
                tau = float(stats.kendalltau(a, b)[0])
                ra, rb = stats.rankdata(a), stats.rankdata(b)
                shift = rb - ra
                order = np.argsort(-np.abs(shift))[:3]
                lo, hi = _boot_rho(a, b, n_boot, rng)
                rows.append(dict(arm=arm, tokenizer=tok, normalization=norm, against=other, n_langs=len(d),
                                 spearman_rho=rho, rho_lo=lo, rho_hi=hi, kendall_tau=tau,
                                 max_rank_shift=float(np.abs(shift).max()),
                                 top_movers=", ".join(f"{d['lang'].iloc[i]} {int(ra[i])}→{int(rb[i])}" for i in order
                                                      if shift[i] != 0)))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------- model refits
def export_models(nitems: pd.DataFrame, langs: pd.DataFrame, model_dir: Path, arm: str, spec: dict,
                  n_boot: int) -> dict:
    """Verse-level tables with one outcome column per normalization, for ``normalization.R``.

    The predictors, blocks and controls are the registered ones (``export.language_predictors``); only the
    outcome changes. Verses shared by every run of the tokenizer are used, as in the registered export.
    """
    from .export import _shared_items

    model_dir.mkdir(parents=True, exist_ok=True)
    lt, kinds, _ = language_predictors(langs)
    keep = list(dict.fromkeys(["lang", "family", "word_order3", *[c for c in kinds if c not in ("family", "word_order3")]]))
    lt = lt[keep]
    files = {}
    ycols = [f"y_{n}" for n in NORMS]
    for tok in sorted(nitems["tokenizer"].unique()):
        d = _shared_items(nitems[nitems["tokenizer"] == tok])
        d = d[["lang", "seed", "item", *ycols]].rename(columns={"item": "verse"}).merge(lt, on="lang", how="inner")
        p = model_dir / f"{arm}_{tok}_verses_normalized.csv"
        d.to_csv(p, index=False)
        files[f"verses_{tok}"] = p.name
        lang_level = d.groupby("lang", as_index=False)[ycols].mean().merge(lt, on="lang")
        # A language left out of a normalization is left out of its language-level fit too.
        for n in NORMS:
            miss = d.loc[d[f"y_{n}"].isna(), "lang"].unique()
            lang_level.loc[lang_level["lang"].isin(miss), f"y_{n}"] = np.nan
        p = model_dir / f"{arm}_{tok}_languages_normalized.csv"
        lang_level.to_csv(p, index=False)
        files[f"languages_{tok}"] = p.name
    nspec = dict(spec, files=files, normalizations=list(NORMS), n_boot=n_boot,
                 confirmatory_script=str(Path(__file__).with_name("confirmatory.R")))
    (model_dir / "normalization_spec.json").write_text(json.dumps(nspec, indent=2))
    return nspec


def refit(model_dir: Path, out_json: Path, timeout: int = 3 * 3600) -> dict:
    from .rstats import r_available

    if not r_available():
        return dict(status="skipped", reason="Rscript with lme4, lmerTest and jsonlite not found")
    p = subprocess.run(["Rscript", str(R_SCRIPT), str(model_dir), str(out_json)], capture_output=True, text=True,
                       timeout=timeout)
    if p.returncode != 0:
        return dict(status="failed", stderr=p.stderr[-4000:])
    out = json.loads(out_json.read_text())
    out["status"] = "ok"
    return out


# ---------------------------------------------------------------------------------------------- driver
def run(res, langs: pd.DataFrame, out: Path, spec: dict | None, arm: str = "bible", repo: str | Path = ".",
        units_csv: str | Path | None = None, n_boot: int = 2000, models: bool = True,
        model_boot: int | None = None) -> dict:
    """Build every normalization table (and the model refits when ``models``); return a summary dict."""
    out = Path(out)
    tables = out / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    sample = set(langs["lang"]) - EXCLUDE_CONFIRMATORY
    items = res.items
    items = items[(items["arm"] == arm) & items["variant"].isna() & items["lang"].isin(sample)]
    # Only the runs that enter the analysis (failed-run rule applied by Results.registered()).
    keys = res.runs[["arm", "lang", "tokenizer", "seed"]]
    items = items.merge(keys, on=["arm", "lang", "tokenizer", "seed"], how="inner")
    if items.empty:
        return dict(status="not run", reason=f"no natural-language runs of arm {arm}")
    items = items.assign(item=items["item"].astype(str))
    synth = arm.startswith("synth")
    units = unit_counts(items, langs, repo=repo, units_csv=units_csv,
                        processed=Path(repo) / "data/processed/synth" if synth else None, bible_text=not synth)
    if units[list(UNITS)].isna().all().all():
        # e.g. the synthetic arm in CI: its text is a release asset, not in the repository, and Bible NT means
        # are never a stand-in for it
        return dict(status="not run", label="exploratory (not registered in prereg/)", arm=arm,
                    reason=f"no unit counts for arm {arm} (test text not present: data/processed/synth/<lang>/)")
    nitems = normalized_items(items, units)
    vals = run_values(nitems)
    means = (vals.groupby(["arm", "tokenizer", "lang"], as_index=False)
             .mean(numeric_only=True).drop(columns="seed"))
    src = units.groupby("lang")["units_source"].first()
    means["units_source"] = means["lang"].map(src)
    means.to_csv(tables / "normalization_values.csv", index=False)
    ranks = rankings(vals, n_boot=n_boot)
    ranks.to_csv(tables / "normalization_rankings.csv", index=False)
    agr = agreement(vals, n_boot=n_boot)
    agr.to_csv(tables / "normalization_agreement.csv", index=False)

    summary = dict(
        status="ok", label="exploratory (not registered in prereg/)", arm=arm,
        n_langs=int(means["lang"].nunique()),
        units_source={k: sorted(v) for k, v in units.groupby("units_source")["lang"].unique().items()},
        no_word_count=sorted(units.loc[units["words"].isna(), "lang"].unique()),
        agreement=agr.to_dict("records"),
    )
    if models and spec is not None:
        mdir = out / "model_data_normalized"
        nb = model_boot if model_boot is not None else max(20, n_boot // 10)
        export_models(nitems, langs, mdir, arm, spec, nb)
        summary["models"] = refit(mdir, out / "normalization.json")
    else:
        summary["models"] = dict(status="skipped", reason="--no-confirmatory" if spec is not None else "no model spec")
    return summary


# ---------------------------------------------------------------------------------------------- report
def _f(x, nd=3):
    from .report import _f as f

    return f(x, nd)


def report_section(s: dict, tok: str = "bpe") -> str:
    from .report import _table

    L = ["\n## Other cost normalizations — exploratory (not registered)\n",
         "The registered outcome is log2 bits per held-out verse. Here each verse's bits are divided by its length "
         "in characters (code points), whitespace words or UTF-8 bytes before taking log2 and averaging over verses; "
         "the same languages, seeds, verses and models are used. Rank agreement is Spearman rho of seed-mean values "
         "against the registered per-verse ranking (95% interval: language bootstrap); Esperanto is left out as in "
         "H1–H3. Per word leaves out languages written without spaces"
         + (f" ({', '.join(s.get('no_word_count') or [])})" if s.get("no_word_count") else "") + ".\n"]
    if s.get("status") != "ok":
        L.append(f"Not run: {s.get('reason', s.get('status'))}\n")
        return "\n".join(L)
    src = s.get("units_source") or {}
    L.append("Unit counts: " + "; ".join(f"{k} ({len(v)} languages)" for k, v in src.items()) + ".\n")
    agr = pd.DataFrame(s.get("agreement") or [])
    if not agr.empty:
        a = agr[agr["against"] == REFERENCE].copy()
        a["normalization"] = a["normalization"].map(LABELS)
        cols = [c for c in ["arm", "tokenizer", "normalization", "n_langs", "spearman_rho", "rho_lo", "rho_hi",
                            "kendall_tau", "max_rank_shift", "top_movers"] if c in a]
        L.append("**Agreement with the registered ranking**\n")
        L.append(_table(a[cols]))
        o = agr[agr["against"] != REFERENCE]
        if not o.empty:
            L.append("\nBetween the alternative normalizations (Spearman rho): "
                     + "; ".join(f"{r.tokenizer}: {LABELS[r.normalization]} vs {LABELS[r.against]} {_f(r.spearman_rho)}"
                                 for r in o.itertuples() if r.spearman_rho == r.spearman_rho) + ".\n")
    m = s.get("models") or {}
    if m.get("status") == "ok":
        L.append("\n**Primary H1–H3 models refit on each normalization** (registered predictors, random effects and "
                 f"SESOI ±{_f(m.get('sesoi'))} log2; H3 bootstrap {m.get('n_boot')} draws, fewer than registered)\n")
        rows = []
        for norm in NORMS:
            r = (m.get("fits") or {}).get(norm) or {}
            row = {"normalization": LABELS[norm]}
            for h in ("H1", "H2"):
                t = r.get(h) or {}
                row[f"{h} estimate"] = t.get("est")
                row[f"{h} 90% CI"] = t.get("ci90")
                row[f"{h} verdict"] = t.get("verdict")
            h3 = r.get("H3") or {}
            lo = h3.get("lower95_one_sided") or {}
            row["H3 min D_g"] = min((v for v in (h3.get("D") or {}).values() if v is not None), default=None) \
                if isinstance(h3.get("D"), dict) else h3.get("D")
            row["H3 min lower bound"] = min((v for v in lo.values() if v is not None), default=None)
            row["H3 verdict"] = h3.get("verdict")
            rows.append(row)
        L.append(_table(rows))
        L.append("\nH1: SOV vs SVO, tokenizer A; H2: agglutinative vs fusional, tokenizer B; both adjusted for the "
                 "writing block. H3: intersection–union test, D_g = writing block's adjusted R² gain minus block g's; the "
                 "smallest D_g and the smallest one-sided 95% lower bound are shown. Under per "
                 "byte the outcome subtracts log2 bytes per verse, which the log byte premium covariate largely "
                 "absorbs.\n")
    else:
        L.append(f"\nModel refits: {m.get('status', 'not run')}"
                 + (f" ({m.get('reason')})" if m.get("reason") else "") + ".\n")
    return "\n".join(L)
