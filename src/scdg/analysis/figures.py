"""Headline and supporting figures. Each function writes PNG (for viewing) and PDF (for the paper).

Colours follow a fixed categorical order, assigned to categories in a fixed sort
order so a category keeps its colour across figures and runs. Figures are drawn close to
the width the paper prints them at, so text stays readable after LaTeX scales them.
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
    "word_order": ["SVO", "SOV", "VSO", "VOS", "verb-initial", "no-dominant"],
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
        "pdf.fonttype": 42, "ps.fonttype": 42,  # embed TrueType: arXiv and NeurIPS reject Type 3 fonts
    })


def _ordered_colors(col: str, values) -> dict:
    present = set(values)
    cats = [c for c in ORDER.get(col, []) if c in present] + sorted(present - set(ORDER.get(col, [])))
    return {c: (PALETTE[i] if i < len(PALETTE) else NEUTRAL) for i, c in enumerate(cats)}


def _save(fig, out: Path, name: str) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    if _NOTE:
        below = min(0.0, fig.get_tightbbox().y0 / fig.get_figheight())  # under any legend hanging below the figure
        fig.text(0.01, below - 0.01, _NOTE, ha="left", va="top", fontsize=8, color="#b3261e", weight="bold")
    paths = [out / f"{name}.png", out / f"{name}.pdf"]
    for p in paths:
        fig.savefig(p)
    plt.close(fig)
    return paths


def _label_points(ax, points, fontsize: float = 7, color: str = INK_2) -> None:
    """Label ``(text, x, y)`` points, trying positions around each until one clears earlier labels and all markers."""
    fig = ax.figure
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    markers = [xy for c in ax.collections for xy in ax.transData.transform(np.ma.filled(c.get_offsets(), np.nan))]
    frame = ax.get_window_extent(renderer)
    placed = []
    spots = [(dx * k, dy * k) for k in (1, 2.2, 3.5, 6) for dx, dy in
             ((5, 3), (5, -9), (-5, 3), (-5, -9), (0, 7), (0, -12))]
    for text, x, y in points:
        best = None
        for dx, dy in spots:
            ha = "left" if dx > 0 else "right" if dx < 0 else "center"
            leader = dict(arrowstyle="-", color=INK_2, lw=0.5, shrinkA=0, shrinkB=3) \
                if max(abs(dx), abs(dy)) > 13 else None
            t = ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, fontsize=fontsize,
                            color=color, arrowprops=leader)
            t.update_positions(renderer)
            bb = matplotlib.text.Text.get_window_extent(t, renderer)  # the text alone, not the leader line
            cost = sum(bb.overlaps(o) for o in placed) * 10 + sum(bb.contains(*m) for m in markers)
            cost += 10 * (bb.x0 < frame.x0 or bb.x1 > frame.x1 or bb.y0 < frame.y0 or bb.y1 > frame.y1)
            if best is None or cost < best[0]:
                if best is not None:
                    best[1].remove()
                best = (cost, t, bb)
            else:
                t.remove()
            if best[0] == 0:
                break
        placed.append(best[2])


def learning_curves(mean_curves: pd.DataFrame, languages: pd.DataFrame, out: Path, arm: str = "bible",
                    tokenizer: str = "bpe", name: str = "fig1_learning_curves") -> list[Path]:
    """Headline figure: every language's learning curve, coloured by word order (left) and morphology (right).

    The untrained checkpoint (0%) is left off: its surprisal is several times the trained range and would
    flatten every difference between languages.
    """
    _style()
    d = mean_curves[(mean_curves["arm"] == arm) & (mean_curves["tokenizer"] == tokenizer)]
    d = d.merge(languages[["lang", "word_order", "morphology"]], on="lang", how="left")
    if (d["frac"] > 0).any():
        d = d[d["frac"] > 0]
    if d.empty:
        return []
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.4), sharey=True)
    for ax, col in zip(axes, ("word_order", "morphology")):
        d = d.assign(**{col: d[col].fillna("not coded")})
        colors = _ordered_colors(col, d[col])
        n = d.drop_duplicates("lang")[col].value_counts()
        for lang, g in d.groupby("lang"):
            cat = g[col].iloc[0]
            # rare categories on top, so they are not buried under the large ones
            ax.plot(g["frac"] * 100, g["y"], color=colors.get(cat, NEUTRAL), lw=1.0, alpha=0.85,
                    zorder=3 - n[cat] / (n.sum() + 1), solid_capstyle="round")
        handles = [plt.Line2D([], [], color=c, lw=2, label=f"{k} ({n.get(k, 0)})") for k, c in colors.items()]
        ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=8)
        ax.set_yscale("log")
        ax.set_xlim(0, 101)
        ax.set_xlabel("Training completed (%)")
        ax.set_title(f"By {LABEL[col].lower()}", loc="left")
    lo, hi = d["y"].min(), d["y"].max()
    ticks = [t for t in (50, 75, 100, 150, 200, 250, 300, 350, 400, 500, 600, 800, 1000, 1500, 2000)
             if lo * 0.95 <= t <= hi * 1.05]
    if len(ticks) >= 2:
        axes[0].set_yticks(ticks, [f"{t:g}" for t in ticks])
        axes[0].yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    axes[0].set_ylabel("Surprisal per held-out verse (bits, log scale)")
    fig.suptitle(f"Learning curves, {d['lang'].nunique()} languages ({arm}, {tokenizer} tokenizer, seed mean)",
                 x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    return _save(fig, out, name)


def ranking_forest(seed_sum: pd.DataFrame, languages: pd.DataFrame, out: Path, arm: str = "bible",
                   name: str = "fig2_rankings") -> list[Path]:
    """Seed-mean final surprisal per verse with confidence intervals, both tokenizers on one axis.

    Languages are sorted by the first tokenizer (BPE when present). A language without runs under a
    tokenizer has no marker for it, and the title says how many have.
    """
    _style()
    d = seed_sum[(seed_sum["arm"] == arm) & (seed_sum["metric"] == "mean_log2_bits")]
    toks = sorted(d["tokenizer"].unique(), key=lambda t: (t != "bpe", t))
    if not toks:  # no runs of this arm yet (e.g. an interim build with only baselines)
        return []
    names = languages.set_index("lang")["name"] if "name" in languages else pd.Series(dtype=str)
    means = d.pivot(index="lang", columns="tokenizer", values="mean").reindex(columns=toks)
    order = list(means.sort_values(toks).index)
    h = max(3.0, 0.158 * len(order) + 1.2)
    fig, ax = plt.subplots(figsize=(6.0, h))
    y = {l: i for i, l in enumerate(order)}
    marks = ("o", "D", "s")
    for i, tok in enumerate(toks):
        g = d[d["tokenizer"] == tok]
        err = np.nan_to_num(np.vstack([g["mean"] - g["ci_lo"], g["ci_hi"] - g["mean"]]))
        offset = 0.0 if len(toks) == 1 else (i - (len(toks) - 1) / 2) * 0.3
        c = PALETTE[i]
        n = len(g)
        label = f"{tok} tokenizer" + (f" ({n} of {len(order)} languages so far)" if n < len(order) else "")
        ax.errorbar(g["mean"], g["lang"].map(y) + offset, xerr=err, fmt=marks[i % 3], ms=3.5, color=c, ecolor=c,
                    markerfacecolor=c if i == 0 else "white", elinewidth=1, capsize=0, label=label)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([names.get(l, l) if isinstance(names.get(l, l), str) else l for l in order], fontsize=7)
    ax.set_ylim(len(order) - 0.5, -0.5)
    ax.set_xlabel("Mean log2 bits per held-out verse (final); fewer is better")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1 + 0.6 / h), fontsize=8)
    lo, hi = int(d["n_seeds"].min()), int(d["n_seeds"].max())
    seeds = f"{hi} seeds" if lo == hi else f"{lo} to {hi} seeds"
    fig.suptitle(f"Final surprisal by language: mean and 95% CI over {seeds}" +
                 (" (no interval with one seed)" if lo < 2 else ""), x=0.01, ha="left", fontsize=10)
    fig.tight_layout()
    return _save(fig, out, name)


def tokenizer_agreement(ranks: pd.DataFrame, out: Path, arm: str = "bible", a: str = "bpe", b: str = "byte",
                        rho: float | None = None, name: str = "fig3_tokenizer_agreement") -> list[Path]:
    """Rank under one tokenizer against rank under the other, among the languages that have runs under both."""
    _style()
    d = ranks[(ranks["arm"] == arm) & (ranks["metric"] == "mean_log2_bits")].pivot(index="lang", columns="tokenizer",
                                                                                   values="rank")
    if a not in d or b not in d:
        return []
    total = len(d)
    d = d[[a, b]].dropna()
    if len(d) < 3:
        return []
    d = d.rank()  # both axes rank the same set of languages, or the diagonal means nothing
    fig, ax = plt.subplots(figsize=(3.8, 3.9))
    n = len(d)
    ax.plot([1, n], [1, n], color=GRID, lw=1.5, zorder=0)
    ax.scatter(d[a], d[b], s=22, color=PALETTE[0], edgecolor="white", linewidth=1, zorder=2)
    ax.set_xlim(0, n + 1)
    ax.set_ylim(0, n + 1)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(matplotlib.ticker.MaxNLocator(6, integer=True))
    ax.set_xlabel(f"Rank under {a} (1 = fewest bits)")
    ax.set_ylabel(f"Rank under {b}")
    t = f"Rank agreement across tokenizers ({arm})"
    if rho is not None:
        t += f"\nSpearman rho = {rho:.3f}"
        if n < total:
            t += f", {n} of {total} languages so far"
    ax.set_title(t, loc="left", fontsize=9)
    ax.set_aspect("equal")
    fig.tight_layout()
    resid = (d[b] - d[a]).abs()
    moved = [l for l in resid.sort_values(ascending=False, kind="stable").index[:6] if resid[l] > 0]
    _label_points(ax, [(l, d.loc[l, a], d.loc[l, b]) for l in moved])
    return _save(fig, out, name)


def scale_slopes(runs: pd.DataFrame, out: Path, arms, name: str, title: str, tokenizer: str = "bpe") -> list[Path]:
    """Slope chart of language ranks across data sizes (supports G2). Rank by mean log2 bits per held-out unit.

    Only languages with a run at every size shown are ranked; the axis label says when some are left out.
    """
    _style()
    present = [a for a in arms if a in set(runs.loc[runs["tokenizer"] == tokenizer, "arm"])]
    if len(present) < 2:
        return []
    d = runs[runs["arm"].isin(present) & (runs["tokenizer"] == tokenizer)]
    wide = d.groupby(["arm", "lang"])["mean_log2_bits"].mean().unstack(0)[present]
    r = wide.dropna().rank(axis=0)
    if len(r) < 2:
        return []
    langs = sorted(r.index)
    fig, ax = plt.subplots(figsize=(4.0, 0.3 * len(langs) + 1.6))
    x = np.arange(len(present))
    for i, l in enumerate(langs):
        c = PALETTE[i % len(PALETTE)]
        ax.plot(x, r.loc[l], color=c, lw=2, ls="-" if i < len(PALETTE) else (0, (4, 1.5)), marker="o", ms=6,
                markeredgecolor="white", markeredgewidth=1.5)
        for xi, ha, dx in ((x[0], "right", -8), (x[-1], "left", 8)):
            ax.annotate(l, (xi, r.loc[l].iloc[0 if ha == "right" else -1]), xytext=(dx, 0), textcoords="offset points",
                        va="center", ha=ha, fontsize=8, color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels([a.split("-", 1)[1].replace("mb", " MB").replace("smax", "S_max") for a in present])
    ax.set_xlim(-0.45, len(present) - 0.55)
    ax.set_yticks(range(1, len(langs) + 1))
    ax.set_ylim(len(langs) + 0.4, 0.6)
    ax.set_ylabel("Rank (1 = fewest bits)")
    label = "Training data per language"
    if len(r) < len(wide):
        label += f"\n({len(r)} of {len(wide)} languages have every size so far)"
    ax.set_xlabel(label)
    ax.set_title(title, loc="left", fontsize=9)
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
    h = max(2.6, 0.27 * len(d) + 1.7)
    fig, axes = plt.subplots(1, 2, figsize=(7.2, h), sharey=True)
    labels = [f"{b}: {v.replace('_', ' ')} (n={n})" for b, v, n in zip(d["base"], d["variant"], d["n_seeds"])]
    yy = np.arange(len(d))
    bases = sorted(d["base"].unique())
    bcol = {b: PALETTE[i] if i < len(PALETTE) else NEUTRAL for i, b in enumerate(bases)}
    # speed differences are a few thousandths: plot them x1000 so the tick labels stay short
    panels = (("mean_log2_bits", "Final surprisal", "Difference in log2 bits per verse", 1.0),
              ("auc_norm", "Learning speed", "Difference in normalized area (x 0.001)", 1000.0))
    for ax, (m, title, xl, k) in zip(axes, panels):
        if m == "mean_log2_bits":
            ax.axvspan(-sesoi, sesoi, color="#eeeeee", zorder=0, lw=0)
        ax.axvline(0, color=INK_2, lw=1)
        for i in range(len(d)):
            ax.plot([k * d.loc[i, f"d_{m}_lo"], k * d.loc[i, f"d_{m}_hi"]], [yy[i], yy[i]], color=INK_2, lw=1)
            conf = d.loc[i, "cls"] == "confirmatory"
            c = bcol[d.loc[i, "base"]]
            ax.plot(k * d.loc[i, f"d_{m}"], yy[i], "o", ms=6, color=c if conf else "white", markeredgecolor=c,
                    markeredgewidth=1.5)
        ax.set_title(title, loc="left")
        ax.set_xlabel(xl, fontsize=8)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(yy)
    axes[0].set_yticklabels(labels, fontsize=8)
    axes[0].set_ylim(len(d) - 0.5, -0.5)
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, label=f"base: {b}") for b, c in bcol.items()]
    handles.append(plt.Line2D([], [], marker="o", ls="", color=INK_2, markerfacecolor="white", label="exploratory"))
    ctrl = "identity control" if (d["control"] == "identity").all() else "control"
    one = " (no interval with one seed)" if (d["n_seeds"] < 2).any() else ""
    fig.suptitle(f"Counterfactuals vs {ctrl} ({tokenizer}): mean and 95% CI over seeds{one}", x=0.01, ha="left",
                 fontsize=10)
    fig.tight_layout()
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.01), ncol=len(handles), fontsize=8)
    return _save(fig, out, name)


H1B_VARIANTS = (  # (variant, label, role); role decides the marker fill
    ("xov", "verb-final (X-O-V), H1b primary", "confirmatory"),
    ("sov", "S-O-V-X (core S/O/V order), secondary", "secondary"),
    ("consistent_head_final", "consistently head-final, secondary", "secondary"),
    ("localshuffle", "local shuffle (all sentences), positive control", "control"),
    ("localshuffle_p25", "local shuffle (25% of sentences), positive control", "control"),
    ("parsenoise", "parse noise (sibling swaps, order kept), control", "control"),
)


def h1b_scale(runs: pd.DataFrame, out: Path, name: str = "fig0_h1b_scale", tokenizer: str = "bpe",
              sesoi: float = 0.070, arms=("un-5mb", "un-50mb", "un-500mb")) -> list[Path]:
    """Headline figure for H1b: UN English variant minus its identity control at each training size.

    Mean over seeds of the run-level mean log2 bits per held-out UN sentence, variant minus identity, with a
    95% Welch interval over seeds (none when a size has one seed, as the 500 MB tier does at first). The
    registered TOST with sentence and seed random effects is in confirmatory.R; this is descriptive.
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
    fig, ax = plt.subplots(figsize=(5.6, 4.2))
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
    ax.set_ylabel("Variant minus identity (log2 bits per sentence)")
    sec = ax.secondary_yaxis("right", functions=(lambda y: (2.0 ** y - 1) * 100, lambda p: np.log2(1 + p / 100)))
    sec.set_ylabel("Change in bits (%)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=7.5)
    ax.margins(x=0.08)
    title = f"H1b: word order at fixed content across scale (UN English, {tokenizer})"
    single = e.loc[e["lo"].isna(), "size"].unique()
    if len(single):
        title += "\nNo interval (one seed): " + ", ".join(f"{x:g} MB" for x in sorted(single))
    ax.set_title(title, loc="left", fontsize=9)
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
    d = d[d.index.isin(set(languages["lang"]))]  # script controls (e.g. uig-latn) are not part of the sample
    if len(d) < 3:
        return []
    rho = d["neural"].rank().corr(d["ngram"].rank())
    fig, ax = plt.subplots(figsize=(4.0, 3.8))
    ax.scatter(d["ngram"], d["neural"], s=22, color=PALETTE[0], edgecolor="white", linewidth=1, zorder=2)
    resid = d["neural"] - np.poly1d(np.polyfit(d["ngram"], d["neural"], 1))(d["ngram"])
    unit = "character" if baseline.endswith("char") else "byte"
    ax.set_xlabel(f"KN {unit} 5-gram: mean log2 bits per verse")
    ax.set_ylabel(f"Neural ({tokenizer}): mean log2 bits per verse")
    ax.set_title(f"Neural vs n-gram baseline ({arm})\nSpearman rho = {rho:.3f}, {len(d)} languages", loc="left",
                 fontsize=9)
    fig.tight_layout()
    far = resid.abs().sort_values(ascending=False).index[:6]
    _label_points(ax, [(l, d.loc[l, "ngram"], d.loc[l, "neural"]) for l in far])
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
    ax.set_xlabel("Shared difficulty: mean over languages of per-content log2 bits")
    ax.set_ylabel("Language-specificity: SD across languages")
    ax.set_title("(b) Hard everywhere vs hard in some languages", loc="left", fontsize=9)
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2)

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
    _label_points(axes[1], [(r.verse_id, r.mean_S, r.sd_S_across_langs)
                            for r in he.nlargest(4, "mean_S").itertuples()], fontsize=6.5)
    return _save(fig, out, name)
