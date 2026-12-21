"""Headline and supporting figures. Each function writes PNG (for viewing) and PDF (for the paper).

Colours follow a fixed categorical order, assigned to categories in a fixed sort
order so a category keeps its colour across figures and runs.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Validated categorical palette (light surface), in slot order.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK = "#191919"
INK_2 = "#666666"
GRID = "#e6e6e6"
NEUTRAL = "#4d4d4d"

ORDER = {
    "word_order": ["SVO", "SOV", "VSO", "VOS", "no-dominant"],
    "morphology": ["isolating", "fusional", "agglutinative", "root-and-pattern", "polysynthetic"],
    "content_type": ["argument", "exhortation", "narrative", "names_lists"],
}
LABEL = {"word_order": "Word order", "morphology": "Morphological type"}
_NOTE: str | None = None


def set_note(note: str | None) -> None:
    """Stamp every following figure with ``note`` (used to mark simulated results)."""
    global _NOTE
    _NOTE = note


def _style():
    plt.rcParams.update({
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9, "axes.edgecolor": INK_2, "axes.labelcolor": INK,
        "xtick.color": INK_2, "ytick.color": INK_2, "text.color": INK, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight", "font.family": "DejaVu Sans",
    })


def _ordered_colors(col: str, values) -> dict:
    present = set(values)
    cats = [c for c in ORDER.get(col, []) if c in present] + sorted(present - set(ORDER.get(col, [])))
    return {c: (PALETTE[i] if i < len(PALETTE) else NEUTRAL) for i, c in enumerate(cats)}


def _save(fig, out: Path, name: str) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    if _NOTE:
        fig.text(0.01, -0.01, _NOTE, ha="left", va="top", fontsize=8, color="#b3261e", weight="bold")
    paths = [out / f"{name}.png", out / f"{name}.pdf"]
    for p in paths:
        fig.savefig(p)
    plt.close(fig)
    return paths


def learning_curves(mean_curves: pd.DataFrame, languages: pd.DataFrame, out: Path, arm: str = "bible",
                    tokenizer: str = "bpe", name: str = "fig1_learning_curves") -> list[Path]:
    """Headline figure: every language's learning curve, coloured by word order (left) and morphology (right)."""
    _style()
    d = mean_curves[(mean_curves["arm"] == arm) & (mean_curves["tokenizer"] == tokenizer)]
    d = d.merge(languages[["lang", "word_order", "morphology"]], on="lang", how="left")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, col in zip(axes, ("word_order", "morphology")):
        colors = _ordered_colors(col, d[col].dropna())
        for lang, g in d.groupby("lang"):
            cat = g[col].iloc[0]
            ax.plot(g["frac"] * 100, g["y"], color=colors.get(cat, NEUTRAL), lw=1.2, alpha=0.85, solid_capstyle="round")
        n = d.drop_duplicates("lang")[col].value_counts()
        handles = [plt.Line2D([], [], color=c, lw=2, label=f"{k} ({n.get(k, 0)})") for k, c in colors.items()]
        ax.legend(handles=handles, title=LABEL[col], loc="upper right", fontsize=8, title_fontsize=8)
        ax.set_yscale("log")
        ax.set_xlabel("Training progress (% of content epochs seen)")
        ax.set_title(f"By {LABEL[col].lower()}", loc="left")
    axes[0].set_ylabel("Surprisal per held-out verse (bits, log scale)")
    fig.suptitle(f"Learning curves, {d['lang'].nunique()} languages, identical content ({arm}, {tokenizer} tokenizer, seed mean)",
                 x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    return _save(fig, out, name)


def ranking_forest(seed_sum: pd.DataFrame, languages: pd.DataFrame, out: Path, arm: str = "bible",
                   name: str = "fig2_rankings") -> list[Path]:
    """Seed-mean final surprisal per verse with confidence intervals, one panel per tokenizer.

    Languages are sorted by the first tokenizer panel (BPE when present) so rows line up.
    """
    _style()
    d = seed_sum[(seed_sum["arm"] == arm) & (seed_sum["metric"] == "mean_log2_bits")]
    toks = sorted(d["tokenizer"].unique(), key=lambda t: (t != "bpe", t))
    if not toks:  # no runs of this arm yet (e.g. an interim build with only baselines)
        return []
    names = languages.set_index("lang")["name"] if "name" in languages else pd.Series(dtype=str)
    first = d[d["tokenizer"] == toks[0]].sort_values("mean")
    order = list(first["lang"])
    h = max(3.0, 0.17 * len(order) + 1.0)
    fig, axes = plt.subplots(1, len(toks), figsize=(4.2 * len(toks), h), sharey=True, squeeze=False)
    y = {l: i for i, l in enumerate(order)}
    for ax, tok in zip(axes[0], toks):
        g = d[d["tokenizer"] == tok].copy()
        g["yy"] = g["lang"].map(y)
        g = g.dropna(subset=["yy"])
        err = np.vstack([g["mean"] - g["ci_lo"], g["ci_hi"] - g["mean"]])
        err = np.nan_to_num(err)
        ax.errorbar(g["mean"], g["yy"], xerr=err, fmt="o", ms=3.5, color=PALETTE[0], ecolor=INK_2, elinewidth=1,
                    capsize=0)
        ax.set_title(f"{tok} tokenizer", loc="left")
        ax.set_xlabel("Mean log2 bits per held-out verse (final)")
        ax.grid(axis="y", visible=False)
    axes[0][0].set_yticks(range(len(order)))
    axes[0][0].set_yticklabels([names.get(l, l) if isinstance(names.get(l, l), str) else l for l in order], fontsize=7)
    axes[0][0].set_ylim(len(order) - 0.5, -0.5)
    n_seeds = int(d["n_seeds"].max()) if len(d) else 0
    fig.suptitle(f"Final surprisal by language (fewest bits at top), mean and 95% CI over {n_seeds} seeds",
                 x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    return _save(fig, out, name)


def tokenizer_agreement(ranks: pd.DataFrame, out: Path, arm: str = "bible", a: str = "bpe", b: str = "byte",
                        rho: float | None = None, name: str = "fig3_tokenizer_agreement") -> list[Path]:
    _style()
    d = ranks[(ranks["arm"] == arm) & (ranks["metric"] == "mean_log2_bits")].pivot(index="lang", columns="tokenizer",
                                                                                   values="rank")
    if a not in d or b not in d:
        return []
    fig, ax = plt.subplots(figsize=(4.6, 4.6))
    n = len(d)
    ax.plot([1, n], [1, n], color=GRID, lw=1.5, zorder=0)
    ax.scatter(d[a], d[b], s=22, color=PALETTE[0], edgecolor="white", linewidth=1, zorder=2)
    resid = (d[b] - d[a]).abs()
    for lang in resid.sort_values(ascending=False).index[:6]:
        ax.annotate(lang, (d.loc[lang, a], d.loc[lang, b]), xytext=(4, 3), textcoords="offset points", fontsize=7,
                    color=INK_2)
    ax.set_xlabel(f"Rank under {a} tokenizer (1 = fewest bits per verse)")
    ax.set_ylabel(f"Rank under {b} tokenizer")
    t = f"Rank agreement across tokenizers ({arm})"
    if rho is not None:
        t += f"\nSpearman rho = {rho:.3f} (G1b, reported, not a gate)"
    ax.set_title(t, loc="left")
    ax.set_aspect("equal")
    fig.tight_layout()
    return _save(fig, out, name)


def scale_slopes(runs: pd.DataFrame, out: Path, arms, name: str, title: str, tokenizer: str = "bpe") -> list[Path]:
    """Slope chart of language ranks across data sizes (supports G2). Rank by mean log2 bits per document."""
    _style()
    present = [a for a in arms if a in set(runs["arm"])]
    if len(present) < 2:
        return []
    d = runs[runs["arm"].isin(present) & (runs["tokenizer"] == tokenizer)]
    r = d.groupby(["arm", "lang"])["mean_log2_bits"].mean().unstack(0)[present].dropna().rank(axis=0)
    langs = sorted(r.index)
    colors = {l: PALETTE[i] if i < len(PALETTE) else NEUTRAL for i, l in enumerate(langs)}
    fig, ax = plt.subplots(figsize=(5.4, 0.42 * len(langs) + 1.6))
    x = np.arange(len(present))
    for l in langs:
        ax.plot(x, r.loc[l], color=colors[l], lw=2, marker="o", ms=6, markeredgecolor="white", markeredgewidth=1.5)
        for xi, ha, dx in ((x[0], "right", -8), (x[-1], "left", 8)):
            ax.annotate(l, (xi, r.loc[l].iloc[0 if ha == "right" else -1]), xytext=(dx, 0), textcoords="offset points",
                        va="center", ha=ha, fontsize=8, color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels([a.split("-", 1)[1].upper().replace("SMAX", "S_max") for a in present])
    ax.set_xlim(-0.5, len(present) - 0.5)
    ax.set_yticks(range(1, len(langs) + 1))
    ax.invert_yaxis()
    ax.set_ylabel("Rank (1 = fewest bits per document)")
    ax.set_xlabel("Training data per language")
    ax.set_title(title, loc="left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    return _save(fig, out, name)


def counterfactual_forest(eff: pd.DataFrame, out: Path, tokenizer: str = "bpe",
                          name: str = "fig5_counterfactual", sesoi: float = 0.070) -> list[Path]:
    """Change vs the identity control in final log2 bits and in normalized learning-curve area, 95% CIs.

    The shaded band on the left panel is the registered equivalence region (+/- SESOI). Hollow markers
    are exploratory (lossy or unregistered) transforms.
    """
    _style()
    d = eff[eff["tokenizer"] == tokenizer].sort_values(["base", "variant"]).reset_index(drop=True)
    if d.empty:
        return []
    fig, axes = plt.subplots(1, 2, figsize=(8.8, max(2.8, 0.34 * len(d) + 1.4)), sharey=True)
    labels = [f"{b}: {v}" for b, v in zip(d["base"], d["variant"])]
    yy = np.arange(len(d))
    bases = sorted(d["base"].unique())
    bcol = {b: PALETTE[i] if i < len(PALETTE) else NEUTRAL for i, b in enumerate(bases)}
    panels = (("mean_log2_bits", "Final surprisal (log2 bits per verse)", "Difference in log2 bits"),
              ("auc_norm", "Learning speed (normalized curve area)", "Difference in area / final"))
    for ax, (m, title, xl) in zip(axes, panels):
        if m == "mean_log2_bits":
            ax.axvspan(-sesoi, sesoi, color="#eeeeee", zorder=0, lw=0)
        ax.axvline(0, color=INK_2, lw=1)
        for i in range(len(d)):
            ax.plot([d.loc[i, f"d_{m}_lo"], d.loc[i, f"d_{m}_hi"]], [yy[i], yy[i]], color=INK_2, lw=1)
            conf = d.loc[i, "cls"] == "confirmatory"
            c = bcol[d.loc[i, "base"]]
            ax.plot(d.loc[i, f"d_{m}"], yy[i], "o", ms=6, color=c if conf else "white", markeredgecolor=c,
                    markeredgewidth=1.5)
        ax.set_title(title, loc="left")
        ax.set_xlabel(xl)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(yy)
    axes[0].set_yticklabels(labels, fontsize=8)
    axes[0].invert_yaxis()
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, label=f"base: {b}") for b, c in bcol.items()]
    handles.append(plt.Line2D([], [], marker="o", ls="", color=INK_2, markerfacecolor="white", label="exploratory"))
    axes[1].legend(handles=handles, loc="lower right", fontsize=8)
    ctrl = "identity control" if (d["control"] == "identity").all() else "control"
    fig.suptitle(f"Single-feature counterfactuals vs {ctrl} ({tokenizer}), mean and 95% CI over seeds; "
                 f"grey band = +/-{sesoi:.3f} equivalence bounds", x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    return _save(fig, out, name)


H1B_VARIANTS = (  # (variant, label, role); role decides the marker fill
    ("xov", "verb-final (X-O-V), H1b primary", "confirmatory"),
    ("sov", "S-O-V-X (core S/O/V order), secondary", "secondary"),
    ("consistent_head_final", "consistently head-final, secondary", "secondary"),
    ("localshuffle", "local shuffle, positive control", "control"),
)


def h1b_scale(runs: pd.DataFrame, out: Path, name: str = "fig0_h1b_scale", tokenizer: str = "bpe",
              sesoi: float = 0.070, arms=("un-5mb", "un-50mb", "un-500mb")) -> list[Path]:
    """Headline figure for H1b: UN English variant minus its identity control at each training size.

    Mean over seeds of the run-level mean log2 bits per held-out document, variant minus identity, with a
    95% Welch interval over seeds (none when a size has one seed, as the 500 MB tier does at first). The
    registered TOST with document and seed random effects is in confirmatory.R; this is descriptive.
    """
    from .counterfactual import welch_diff

    _style()
    size = {a: float(a.split("-", 1)[1].lower().replace("mb", "")) for a in arms}
    d = runs[runs["arm"].isin(arms) & (runs["tokenizer"] == tokenizer) & runs["lang"].str.startswith("eng-cf-")]
    if d.empty:
        return []
    rows = []
    for arm, g in d.groupby("arm"):
        ctrl = g.loc[g["lang"] == "eng-cf-identity", "mean_log2_bits"]
        if ctrl.empty:
            continue
        for v, _, _ in H1B_VARIANTS:
            x = g.loc[g["lang"] == f"eng-cf-{v}", "mean_log2_bits"]
            if x.empty:
                continue
            diff, lo, hi, _ = welch_diff(x, ctrl)
            rows.append(dict(variant=v, size=size[arm], d=diff, lo=lo, hi=hi, n=len(x)))
    if not rows:
        return []
    e = pd.DataFrame(rows).sort_values("size")
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.axhspan(-sesoi, sesoi, color="#eeeeee", zorder=0, lw=0)
    ax.axhline(0, color=INK_2, lw=1)
    for i, (v, label, role) in enumerate(H1B_VARIANTS):
        g = e[e["variant"] == v]
        if g.empty:
            continue
        c = PALETTE[i]
        ax.plot(g["size"], g["d"], color=c, lw=1.8, ls="-" if role == "confirmatory" else "--")
        ok = g["lo"].notna()
        ax.errorbar(g.loc[ok, "size"], g.loc[ok, "d"], yerr=np.vstack([g.loc[ok, "d"] - g.loc[ok, "lo"],
                    g.loc[ok, "hi"] - g.loc[ok, "d"]]), fmt="none", ecolor=c, elinewidth=1.2, capsize=2)
        ax.plot(g["size"], g["d"], "o", ms=6, color=c if role == "confirmatory" else "white", markeredgecolor=c,
                markeredgewidth=1.5, label=label)
    ax.set_xscale("log")
    ax.set_xticks(sorted(e["size"].unique()))
    ax.set_xticklabels([f"{s:g} MB" for s in sorted(e["size"].unique())])
    ax.minorticks_off()
    ax.set_xlabel("Training data (English UTF-8 bytes, log scale)")
    ax.set_ylabel("Variant minus identity (log2 bits per document)")
    sec = ax.secondary_yaxis("right", functions=(lambda y: (2.0 ** y - 1) * 100, lambda p: np.log2(1 + p / 100)))
    sec.set_ylabel("Change in bits (%)")
    ax.legend(loc="center left", fontsize=7.5)
    ax.set_title(f"H1b: word order at fixed content across scale (UN English, {tokenizer}); grey band = +/-{sesoi:.3f}",
                 loc="left", fontsize=9)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    return _save(fig, out, name)


def ngram_agreement(seed_sum: pd.DataFrame, languages: pd.DataFrame, out: Path, arm: str = "bible",
                    tokenizer: str = "bpe", baseline: str = "ngram-char", name: str = "fig6_ngram_baseline") -> list[Path]:
    """Neural final surprisal against the non-neural KN 5-gram baseline, one point per language."""
    _style()
    m = seed_sum[seed_sum["metric"] == "mean_log2_bits"]
    a = m[(m["arm"] == arm) & (m["tokenizer"] == tokenizer)].set_index("lang")["mean"]
    b = m[m["arm"] == f"{arm}-{baseline}"].set_index("lang")["mean"]
    d = pd.concat([a.rename("neural"), b.rename("ngram")], axis=1).dropna()
    if len(d) < 3:
        return []
    rho = d["neural"].rank().corr(d["ngram"].rank())
    fig, ax = plt.subplots(figsize=(4.6, 4.2))
    ax.scatter(d["ngram"], d["neural"], s=22, color=PALETTE[0], edgecolor="white", linewidth=1, zorder=2)
    resid = d["neural"] - np.poly1d(np.polyfit(d["ngram"], d["neural"], 1))(d["ngram"])
    for lang in resid.abs().sort_values(ascending=False).index[:6]:
        ax.annotate(lang, (d.loc[lang, "ngram"], d.loc[lang, "neural"]), xytext=(4, 3), textcoords="offset points",
                    fontsize=7, color=INK_2)
    unit = "character" if baseline.endswith("char") else "byte"
    ax.set_xlabel(f"KN {unit} 5-gram: mean log2 bits per verse")
    ax.set_ylabel(f"Neural ({tokenizer}): mean log2 bits per verse")
    ax.set_title(f"Neural vs n-gram baseline ({arm}), Spearman rho = {rho:.3f}", loc="left", fontsize=9)
    fig.tight_layout()
    return _save(fig, out, name)


def verse_difficulty(d: dict, out: Path, arm: str = "bible", tokenizer: str = "bpe",
                     name: str = "fig7_verse_difficulty") -> list[Path]:
    """Exploratory: (a) cross-language correlation of per-content verse difficulty, languages ordered by family;
    (b) shared difficulty vs language-specificity per verse; (c) total difficulty vs content length."""
    _style()
    R, fam, v = d["R"], d["family"], d["verses"]
    order = sorted(R.index, key=lambda l: (str(fam.get(l, "")), l))
    R = R.loc[order, order]
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.4), gridspec_kw=dict(width_ratios=[1.15, 1, 1]))
    ax = axes[0]
    vmax = max(0.05, float(np.nanmax(np.abs(R.to_numpy()[~np.eye(len(R), dtype=bool)]))))
    im = ax.imshow(R.to_numpy(), cmap="RdBu_r", vmin=-vmax, vmax=vmax, interpolation="nearest")
    fs = 7 if len(R) <= 30 else 5
    ax.set_xticks(range(len(R)), R.index, rotation=90, fontsize=fs)
    ax.set_yticks(range(len(R)), R.index, fontsize=fs)
    ax.grid(False)
    # family blocks
    f = [str(fam.get(l, "")) for l in order]
    edges = [i for i in range(1, len(f)) if f[i] != f[i - 1]]
    for e in edges:
        ax.axhline(e - 0.5, color="white", lw=0.8)
        ax.axvline(e - 0.5, color="white", lw=0.8)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    cb.set_label("Spearman rho, per-content difficulty", fontsize=8)
    off = R.to_numpy()[~np.eye(len(R), dtype=bool)]
    ax.set_title(f"(a) Verse difficulty agrees across languages\nmean pairwise rho = {off.mean():.2f} "
                 f"(ordered by family)", loc="left", fontsize=9)

    colors = _ordered_colors("content_type", v["content_type"].fillna("uncoded"))
    ax = axes[1]
    for ct, g in v.groupby(v["content_type"].fillna("uncoded")):
        ax.scatter(g["mean_S"], g["sd_S_across_langs"], s=12, color=colors[ct], alpha=0.75, edgecolor="none",
                   label=ct.replace("_", " and "), zorder=2)
    he = v[v["class"] == "hard_everywhere"]
    ax.scatter(he["mean_S"], he["sd_S_across_langs"], s=36, facecolor="none", edgecolor=INK, linewidth=0.9,
               label=f"hard everywhere ({len(he)})", zorder=3)
    hs = v[v["class"] == "hard_in_some"]
    ax.scatter(hs["mean_S"], hs["sd_S_across_langs"], s=36, marker="D", facecolor="none", edgecolor=INK_2,
               linewidth=0.7, label=f"hard in some ({len(hs)})", zorder=3)
    for r in he.nlargest(4, "mean_S").itertuples():
        ax.annotate(r.verse_id, (r.mean_S, r.sd_S_across_langs), xytext=(4, 3), textcoords="offset points",
                    fontsize=6.5, color=INK_2)
    ax.set_xlabel("Shared difficulty: mean over languages of per-content log2 bits")
    ax.set_ylabel("Language-specificity: SD across languages")
    ax.set_title("(b) Hard everywhere vs hard in some languages", loc="left", fontsize=9)
    ax.legend(fontsize=7, loc="upper left")

    ax = axes[2]
    for ct, g in v.groupby(v["content_type"].fillna("uncoded")):
        ax.scatter(g["log2_length"], g["mean_D"], s=12, color=colors[ct], alpha=0.75, edgecolor="none", zorder=2)
    ok = v[["log2_length", "mean_D"]].dropna()
    if len(ok) > 2 and ok["log2_length"].std() > 0:
        b = np.polyfit(ok["log2_length"], ok["mean_D"], 1)
        xs = np.linspace(ok["log2_length"].min(), ok["log2_length"].max(), 2)
        ax.plot(xs, np.poly1d(b)(xs), color=NEUTRAL, lw=1, zorder=1)
        ax.text(0.02, 0.96, f"slope {b[0]:.2f}", transform=ax.transAxes, fontsize=7.5, color=INK_2, va="top")
    ax.set_xlabel("Content length: centred log2 bytes, mean over languages")
    ax.set_ylabel("Total difficulty: centred log2 bits, mean over languages")
    ax.set_title("(c) Length drives total bits", loc="left", fontsize=9)
    fig.suptitle(f"Exploratory: per-verse difficulty across languages ({arm}, {tokenizer})", x=0.01, ha="left",
                 fontsize=10)
    fig.tight_layout()
    return _save(fig, out, name)
