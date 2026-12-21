"""Per-verse difficulty across languages. EXPLORATORY: none of this is registered (prereg section 7).

Question: which held-out verses are hard in every language, which only in some, and what about a
verse (length, content type, proper-noun density, translation freedom) goes with its difficulty.

Inputs are the per-verse bits the trainer already writes (``verse_bits.tsv``: bits, tokens, bytes per
verse) plus verse metadata that never needs the test text to be read by hand:

* **length**: the verse's content length on a cross-language scale, ``L_v`` = mean over languages of the
  verse's log2 UTF-8 bytes centred within each language. It measures how much content a verse has,
  not how long one translation made it.
* **content type**: ``data/bible/verse_sections.csv``, coded from standard outlines of the test books
  (greetings and closings, vice and virtue lists -> ``names_lists``; autobiographical and travel report
  -> ``narrative``; doctrinal argument -> ``argument``; paraenesis -> ``exhortation``). Provisional.
* **translation freedom**: the SD across languages of the verse x language residual of log2 bytes after
  removing language and verse means. Verses whose translations disagree in length are ones translators
  rendered more freely (expansions, paraphrase, added connectives).
* **proper-noun density** (optional): ``verse_meta.csv`` with columns ``verse_id, proper_noun_density``,
  written by ``python -m scdg.analysis verse-meta`` from the English test text **after the
  pre-registration freeze** (the analysis choices here were made without opening the test books). Absent
  -> the column is reported as not available.

Difficulty measures, per language l and verse v (mean over seeds, final checkpoint, primary tokenizer):

* ``D[l, v]`` = log2 bits, centred within language (total difficulty; dominated by length).
* ``S[l, v]`` = residual of ``D[l, v]`` on ``L_v`` within language (per-content difficulty: how much
  harder the verse is than its amount of content predicts in that language).

A verse is **hard everywhere** if it is in the top quintile of ``S`` in at least 75% of languages,
**hard in some** if it is in the top quintile in at least 20% of languages but in the bottom half in at
least 25% of them. Thresholds are descriptive choices, fixed here before any real result exists.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

TOP_Q = 0.8           # top quintile within language
EVERYWHERE = 0.75     # share of languages where the verse is in the top quintile
SOME_TOP = 0.20
SOME_BOTTOM = 0.25
CONTENT_TYPES = ["argument", "exhortation", "narrative", "names_lists"]
SECTIONS_CSV = Path("data/bible/verse_sections.csv")

_REF = re.compile(r"^([0-9A-Z]{3})[ .](\d+)[:.](\d+)")


def parse_ref(verse_id: str) -> tuple[str, int, int] | None:
    """``GAL 1:1``, ``GAL 1:1-2``, ``GAL 1:31-2:1`` or ``GAL.1.1`` -> (book, chapter, verse) of the first verse."""
    m = _REF.match(str(verse_id))
    return (m.group(1), int(m.group(2)), int(m.group(3))) if m else None


def load_sections(path: str | Path = SECTIONS_CSV) -> pd.DataFrame:
    df = pd.read_csv(path, comment="#")
    for side in ("start", "end"):
        cv = df[side].astype(str).str.split(":", expand=True).astype(int)
        df[f"{side}_c"], df[f"{side}_v"] = cv[0], cv[1]
    bad = set(df["content_type"]) - set(CONTENT_TYPES)
    if bad:
        raise ValueError(f"{path}: unknown content types {sorted(bad)}")
    return df


def content_type(verse_ids, sections: pd.DataFrame) -> list[str | None]:
    """Content type of each verse: the last matching row wins, so specific rows follow the book's broad ones."""
    out = []
    by_book = {b: g for b, g in sections.groupby("book", sort=False)}
    for vid in verse_ids:
        ref = parse_ref(vid)
        lab = None
        if ref and ref[0] in by_book:
            b, c, v = ref
            for r in by_book[b].itertuples():
                if (r.start_c, r.start_v) <= (c, v) <= (r.end_c, r.end_v):
                    lab = r.content_type
        out.append(lab)
    return out


def _verse_bytes(results: Path, arm: str, tokenizer: str, langs: list[str]) -> pd.DataFrame:
    """Bytes per verse per language from one run's ``verse_bits.tsv`` (bytes do not depend on seed)."""
    rows = []
    for lang in langs:
        for tok in (tokenizer, *sorted(p.name for p in (results / arm / lang).glob("*") if p.name != tokenizer)):
            tsvs = sorted((results / arm / lang / tok).glob("seed*/verse_bits.tsv"))
            if tsvs:
                with tsvs[0].open() as fh:
                    rd = csv.DictReader(fh, delimiter="\t")
                    if "bytes" in (rd.fieldnames or []):
                        rows += [(lang, r["verse_id"], float(r["bytes"])) for r in rd]
                break
    return pd.DataFrame(rows, columns=["lang", "item", "bytes"])


def _matrix(items: pd.DataFrame, arm: str, tokenizer: str) -> pd.DataFrame:
    it = items[(items["arm"] == arm) & (items["tokenizer"] == tokenizer) & items["variant"].isna()]
    m = it.groupby(["lang", "item"])["log2_bits"].mean().unstack("item")
    return m.dropna(axis=1)  # verses present in every language


def _residualize(D: pd.DataFrame, L: pd.Series) -> pd.DataFrame:
    x = L.reindex(D.columns).to_numpy()
    x = x - x.mean()
    S = D.copy()
    for lang in D.index:
        y = D.loc[lang].to_numpy()
        b = (x @ y) / (x @ x) if (x @ x) > 0 else 0.0
        S.loc[lang] = y - b * x
    return S


def _spearman_matrix(M: pd.DataFrame) -> pd.DataFrame:
    r = stats.spearmanr(M.to_numpy().T).statistic
    r = np.atleast_2d(r)
    return pd.DataFrame(r, index=M.index, columns=M.index)


def _split_half(M: pd.DataFrame, rng: np.random.Generator, reps: int = 200) -> float:
    """Spearman-Brown reliability of verse means from random halves of the languages."""
    n = len(M)
    if n < 4:
        return float("nan")
    vals = []
    A = M.to_numpy()
    for _ in range(reps):
        p = rng.permutation(n)
        a, b = A[p[: n // 2]].mean(0), A[p[n // 2:]].mean(0)
        r = stats.spearmanr(a, b).statistic
        vals.append(2 * r / (1 + r))
    return float(np.mean(vals))


def _seed_ceiling(items: pd.DataFrame, arm: str, tokenizer: str, L: pd.Series) -> float:
    """Mean within-language correlation of per-content difficulty between two seeds: the noise ceiling."""
    it = items[(items["arm"] == arm) & (items["tokenizer"] == tokenizer) & items["variant"].isna()]
    rs = []
    for _, g in it.groupby("lang"):
        w = g.pivot_table(index="seed", columns="item", values="log2_bits").dropna(axis=1)
        if len(w) < 2 or w.shape[1] < 5:
            continue
        w = w.sub(w.mean(axis=1), axis=0)
        S = _residualize(w, L)
        rs.append(stats.spearmanr(S.iloc[0], S.iloc[1]).statistic)
    return float(np.mean(rs)) if rs else float("nan")


def _ols(df: pd.DataFrame, y: str, cont: list[str], cat: str | None) -> pd.DataFrame:
    """OLS with HC3 standard errors; continuous predictors standardized (coefficient per 1 SD)."""
    import statsmodels.api as sm

    d = df.dropna(subset=[y, *cont]).copy()
    cont = [c for c in cont if d[c].std() > 0]
    X = pd.DataFrame(index=d.index)
    for c in cont:
        X[c] = (d[c] - d[c].mean()) / d[c].std()
    if cat and d[cat].notna().any() and d[cat].nunique() > 1:
        levels = [c for c in CONTENT_TYPES if c in set(d[cat])]
        for lv in levels[1:]:
            X[f"{cat}={lv}"] = (d[cat] == lv).astype(float)
    X = sm.add_constant(X, has_constant="add")
    if len(d) <= X.shape[1] + 2:
        return pd.DataFrame()
    fit = sm.OLS(d[y].to_numpy(), X.to_numpy()).fit(cov_type="HC3")
    ci = fit.conf_int()
    return pd.DataFrame({"outcome": y, "term": X.columns, "coef": fit.params, "se": fit.bse, "ci_lo": ci[:, 0],
                         "ci_hi": ci[:, 1], "p": fit.pvalues, "n": len(d), "r2": fit.rsquared})


def analyze(res, langs: pd.DataFrame, results: str | Path, out_tables: Path, arm: str = "bible",
            tokenizer: str = "bpe", sections: str | Path | None = SECTIONS_CSV,
            verse_meta: str | Path | None = None, seed: int = 20261221) -> dict:
    """Write the verse tables and return a summary dict (also the inputs of :func:`figures.verse_difficulty`)."""
    results = Path(results)
    D_raw = _matrix(res.items, arm, tokenizer)
    if "lang" in langs:  # the sample only: script-control extras (uig-latn, arb-latn) stay out
        D_raw = D_raw[D_raw.index.isin(set(langs["lang"]))]
    if D_raw.shape[0] < 3 or D_raw.shape[1] < 10:
        return dict(status="skipped", reason=f"need >= 3 languages and >= 10 shared verses in {arm}/{tokenizer}")
    D = D_raw.sub(D_raw.mean(axis=1), axis=0)
    verses = list(D.columns)

    by = _verse_bytes(results, arm, tokenizer, list(D.index))
    B = by.pivot(index="lang", columns="item", values="bytes").reindex(index=D.index, columns=verses) \
        if not by.empty else pd.DataFrame(index=D.index, columns=verses, dtype=float)
    have_bytes = bool(B.notna().all(axis=None)) and len(B) == len(D)
    if have_bytes:
        lb = np.log2(B.astype(float))
        lbc = lb.sub(lb.mean(axis=1), axis=0)
        L = lbc.mean(axis=0)
        resid = lbc.sub(L, axis=1)
        freedom = resid.std(axis=0, ddof=1)
        L_note = "cross-language mean of centred log2 bytes"
    else:
        # jsonl runs carry no bytes: fall back on tokens-free proxy, the mean total difficulty (circular; flagged)
        L = D.mean(axis=0)
        freedom = pd.Series(np.nan, index=verses)
        L_note = "no bytes in the results; length proxied by mean log2 bits (S is then not interpretable)"
    S = _residualize(D, L)

    pct = S.rank(axis=1, pct=True)
    share_top = (pct > TOP_Q).mean(axis=0)
    share_bottom = (pct <= 0.5).mean(axis=0)
    cls = np.where(share_top >= EVERYWHERE, "hard_everywhere",
                   np.where((share_top >= SOME_TOP) & (share_bottom >= SOME_BOTTOM), "hard_in_some", "other"))
    E = S.sub(S.mean(axis=0), axis=1)  # verse x language interaction

    v = pd.DataFrame({"verse_id": verses})
    v["book"] = [(parse_ref(x) or ("?",))[0] for x in verses]
    v["log2_length"] = L.reindex(verses).to_numpy()
    v["mean_D"] = D.mean(axis=0).to_numpy()
    v["mean_S"] = S.mean(axis=0).to_numpy()
    v["sd_S_across_langs"] = S.std(axis=0, ddof=1).to_numpy()
    v["share_langs_top_quintile"] = share_top.to_numpy()
    v["share_langs_bottom_half"] = share_bottom.to_numpy()
    v["class"] = cls
    v["translation_freedom"] = freedom.reindex(verses).to_numpy()
    v["content_type"] = content_type(verses, load_sections(sections)) if sections and Path(sections).exists() else None
    pn_status = "not available (build verse_meta.csv after the freeze: python -m scdg.analysis verse-meta)"
    v["proper_noun_density"] = np.nan
    if verse_meta and Path(verse_meta).exists():
        meta = pd.read_csv(verse_meta)
        v = v.drop(columns="proper_noun_density").merge(meta[["verse_id", "proper_noun_density"]], on="verse_id",
                                                         how="left")
        pn_status = f"from {verse_meta} ({int(v['proper_noun_density'].notna().sum())} verses matched)"

    fam = langs.set_index("lang")["family"].reindex(D.index) if "family" in langs else pd.Series("?", index=D.index)
    # language-specific hard pairs: interaction more than 3 robust SDs above the verse's cross-language mean
    mad = 1.4826 * np.median(np.abs(E.to_numpy() - np.median(E.to_numpy())))
    pairs = E.stack().rename("interaction").reset_index().rename(columns={"item": "verse_id"})
    pairs = pairs[pairs["interaction"] > 3 * mad].sort_values("interaction", ascending=False)
    pairs["family"] = pairs["lang"].map(fam)
    by_lang = pairs.groupby(["lang", "family"]).size().rename("n_language_specific_hard").reset_index() \
        .sort_values("n_language_specific_hard", ascending=False)

    R_S, R_D = _spearman_matrix(S), _spearman_matrix(D)
    off = ~np.eye(len(R_S), dtype=bool)
    same = (fam.to_numpy()[:, None] == fam.to_numpy()[None, :]) & off
    rng = np.random.default_rng(seed)
    corr = dict(
        n_langs=int(len(S)), n_verses=int(len(verses)),
        mean_pairwise_rho_S=float(R_S.to_numpy()[off].mean()),
        median_pairwise_rho_S=float(np.median(R_S.to_numpy()[off])),
        min_pairwise_rho_S=float(R_S.to_numpy()[off].min()),
        mean_pairwise_rho_D=float(R_D.to_numpy()[off].mean()),
        within_family_rho_S=float(R_S.to_numpy()[same].mean()) if same.any() else None,
        between_family_rho_S=float(R_S.to_numpy()[off & ~same].mean()),
        split_half_reliability_S=_split_half(S, rng),
        seed_noise_ceiling_S=_seed_ceiling(res.items, arm, tokenizer, L),
        share_variance_shared_S=float(S.mean(axis=0).var(ddof=1) / S.to_numpy().var(ddof=1)),
    )
    other_tok = sorted(set(res.items.loc[res.items["arm"] == arm, "tokenizer"]) - {tokenizer})
    if other_tok:
        D2 = _matrix(res.items, arm, other_tok[0])
        common = [c for c in verses if c in D2.columns]
        if len(common) >= 10:
            S2 = _residualize(D2[common].sub(D2[common].mean(axis=1), axis=0), L)
            corr[f"verse_mean_rho_{tokenizer}_vs_{other_tok[0]}"] = float(
                stats.spearmanr(S[common].mean(axis=0), S2.mean(axis=0)).statistic)

    reg = pd.concat([
        _ols(v, "mean_S", ["log2_length", "proper_noun_density", "translation_freedom"], "content_type"),
        _ols(v, "sd_S_across_langs", ["log2_length", "proper_noun_density", "translation_freedom"], "content_type"),
    ], ignore_index=True)
    rho = []
    for y in ("mean_D", "mean_S", "sd_S_across_langs"):
        for x in ("log2_length", "proper_noun_density", "translation_freedom"):
            d = v[[x, y]].dropna()
            if len(d) > 5 and d[x].std() > 0:
                r = stats.spearmanr(d[x], d[y])
                rho.append(dict(outcome=y, predictor=x, rho=float(r.statistic), p=float(r.pvalue), n=len(d)))
    by_type = (v.dropna(subset=["content_type"]).groupby("content_type")
               .agg(n=("verse_id", "size"), mean_S=("mean_S", "mean"), mean_D=("mean_D", "mean"),
                    sd_S_across_langs=("sd_S_across_langs", "mean"),
                    share_hard_everywhere=("class", lambda c: float((c == "hard_everywhere").mean())))
               .reset_index()) if v["content_type"].notna().any() else pd.DataFrame()

    out_tables.mkdir(parents=True, exist_ok=True)
    v.sort_values("mean_S", ascending=False).to_csv(out_tables / "verse_difficulty.csv", index=False)
    pairs.to_csv(out_tables / "verse_language_specific_hard.csv", index=False)
    R_S.to_csv(out_tables / "verse_difficulty_lang_corr.csv")
    reg.to_csv(out_tables / "verse_difficulty_regression.csv", index=False)
    pd.DataFrame(rho).to_csv(out_tables / "verse_difficulty_spearman.csv", index=False)
    if not by_type.empty:
        by_type.to_csv(out_tables / "verse_difficulty_by_type.csv", index=False)

    return dict(
        status="ok", arm=arm, tokenizer=tokenizer, length_measure=L_note, proper_noun_density=pn_status,
        n_hard_everywhere=int((v["class"] == "hard_everywhere").sum()),
        n_hard_in_some=int((v["class"] == "hard_in_some").sum()),
        hard_everywhere=v.loc[v["class"] == "hard_everywhere"].sort_values("mean_S", ascending=False)
        [["verse_id", "content_type", "mean_S", "share_langs_top_quintile"]].head(15).to_dict("records"),
        hard_in_some=v.loc[v["class"] == "hard_in_some"].sort_values("sd_S_across_langs", ascending=False)
        [["verse_id", "content_type", "mean_S", "sd_S_across_langs", "share_langs_top_quintile"]].head(10)
        .to_dict("records"),
        language_specific_by_lang=by_lang.head(10).to_dict("records"),
        n_language_specific_pairs=int(len(pairs)),
        correlation=corr, regression=reg.to_dict("records"), spearman=rho,
        by_type=by_type.to_dict("records") if not by_type.empty else [],
        _plot=dict(R=R_S, family=fam, verses=v),
    )


# ---------------------------------------------------------------------------------------------------------
# Verse metadata from the English test text (run only after the pre-registration freeze for --split test)

DIVINE = {"God", "Lord", "Christ", "Jesus", "Spirit", "Father", "Son", "Holy", "Messiah", "Savior", "Saviour"}
NOT_NAMES = {"I", "O", "Amen"}
_TOKEN = re.compile(r"[A-Za-z][A-Za-z'’-]*")


def proper_noun_density(text: str) -> tuple[float, float, int]:
    """(proper-noun density, divine-name density, word count) of one English verse.

    A proper noun is a capitalized word that is not sentence-initial (start of verse, or after . ! ? :
    ; or an opening quote) and not in a small stoplist; divine names and titles are counted apart
    because they occur in nearly every epistle verse and are not the 'names' the question is about.
    """
    words = 0
    pn = dv = 0
    initial = True
    for m in re.finditer(r"[A-Za-z][A-Za-z'’-]*|[.!?:;“\"‘(]", text):
        tok = m.group(0)
        if not _TOKEN.fullmatch(tok):
            initial = tok in ".!?:;“\"‘("
            continue
        words += 1
        if tok[0].isupper() and not initial and tok not in NOT_NAMES:
            if tok in DIVINE:
                dv += 1
            else:
                pn += 1
        initial = False
    return (pn / words if words else 0.0, dv / words if words else 0.0, words)


def build_verse_meta(data_dir: str | Path, out: str | Path, split: str = "test") -> pd.DataFrame:
    data_dir = Path(data_dir)
    ids = (data_dir / f"{split}_ids.txt").read_text(encoding="utf-8").splitlines()
    lines = (data_dir / f"{split}.txt").read_text(encoding="utf-8").split("\n")[: len(ids)]
    rows = []
    for vid, t in zip(ids, lines):
        p, d, n = proper_noun_density(t)
        rows.append(dict(verse_id=vid, proper_noun_density=round(p, 4), divine_name_density=round(d, 4), n_words=n))
    df = pd.DataFrame(rows)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df
