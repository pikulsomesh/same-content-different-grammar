#!/usr/bin/env python3
"""Draw every figure in the paper from recorded results, in one style (paper/style.py).

    python paper/figures.py                                   # analysis from the `progress` branch
    python paper/figures.py --analysis /path/to/interim/analysis

Inputs (nothing is typed in by hand):
  * <analysis>/summary.json      registered mixed-model estimates (confirmatory.R) and gates
  * <analysis>/tables/*.csv      run-level and seed-level tables written by the analysis pipeline
  * results/counterfactual/per_verse_cost/{summary.json,verses.csv}   scripts/cf_per_verse_cost.py
  * paper/figdata/*.json         outputs of the exploratory probes, refreshed with `make figdata`:
        content_share.json        scripts/content_share_probe.py --json
        fingerprint.json          scripts/translation_fingerprint_probe.py --json
        rank_stability.json       scripts/ranking_stability.py --json
  * Arzt et al. (2026), Table 1: median SOV/SVO bits-per-English-character ratio at 5, 10, 100 MB and 1 GB
    (1.00, 1.01, 1.06, 1.10), drawn as a cited reference, not as our data.

Outputs: paper/figures/fig_*.pdf (TrueType fonts) and .png (300 dpi, for the results site).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

PAPER = Path(__file__).resolve().parent
REPO = PAPER.parent
sys.path.insert(0, str(PAPER))
import style as S  # noqa: E402

OUT = PAPER / "figures"
FIGDATA = PAPER / "figdata"
ARZT = {5: 1.00, 10: 1.01, 100: 1.06, 1000: 1.10}   # Arzt et al. 2026, Table 1 (median SOV/SVO ratio)

NAMES = {}  # ISO code -> English name, filled from languages_used.csv


def _save(fig, name):
    OUT.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}")
    import matplotlib.pyplot as plt
    plt.close(fig)
    print(f"wrote figures/{name}.pdf")


def welch(x, y):
    """Mean difference x - y with a 95% Welch interval; no interval with fewer than 2 values on a side."""
    from scipy import stats
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = x.mean() - y.mean()
    if len(x) < 2 or len(y) < 2:
        return d, np.nan, np.nan
    vx, vy = x.var(ddof=1) / len(x), y.var(ddof=1) / len(y)
    se = np.sqrt(vx + vy)
    df = (vx + vy) ** 2 / (vx ** 2 / (len(x) - 1) + vy ** 2 / (len(y) - 1)) if se > 0 else 1
    t = stats.t.ppf(0.975, df)
    return d, d - t * se, d + t * se


def order_class(wo):
    return wo if wo in ("SOV", "SVO") else "other"



# ----------------------------------------------------------------------------------------------------------
# Figure 1: the design at a glance (numbers from generated/numbers.tex, written by make_numbers.py)
# ----------------------------------------------------------------------------------------------------------
def fig_schematic():
    import re
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    K = {k: v.replace("$-$", "\u2212") for k, v in
         re.findall(r"\\NumSet\{([^}]*)\}\{([^}]*)\}", (PAPER / "generated" / "numbers.tex").read_text())}
    W, H = S.TEXT, 2.05
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    w, h, gap, x0 = 1.72, 0.50, 0.16, 0.74
    xs = [x0 + i * (w + gap) for i in range(3)]
    y_top, y_bot = 1.50, 0.04
    top = [("Held fixed", "UN English text at 5, 50, 500 MB\nand a 10M-parameter model"),
           ("Held fixed", "one New Testament (English,\nHindi, Turkish) and the recipe"),
           ("Held fixed", "673 held-out verses,\nthe same in every language")]
    bot = [("Changed: clause order", "\u201cThe king the old man a house\nin the city gave.\u201d"),
           ("Changed: one feature", "order, case, gender, script or\nsuffix fusion, by a parsed rule"),
           ("Changed: the language", "50 translations from 18 families,\ntrained separately")]
    mid = [("RQ1  word order \u00d7 data", f"{K['h1b.xov.5']} to {K['h1b.xov.50']}%",
            f"extra bits, verb-final vs. identity\nparse-noise control: {K['h1b.pn.5']}/{K['h1b.pn.50']}%"),
           ("RQ2  single edits", f"{K['h4.conf.min']} to {K['h4.conf.max']}%",
            f"extra bits, {K['h4.nconf']} confirmatory edits\nparse-noise control: {K['h4.eng.parsenoise']}%"),
           ("RQ3  50 languages", f"{K['cs.verse']}% vs. {K['cs.language']}%",
            "share of variance in per-verse bits\nverse (content) vs. language")]

    def box(x, y, title, body, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06", fc="white", ec=color,
                                    lw=1.0))
        ax.text(x + w / 2, y + h * 0.75, title, ha="center", va="center", fontsize=7.5, fontweight="bold",
                color=color)
        ax.text(x + w / 2, y + h * 0.33, body, ha="center", va="center", fontsize=6.6, color=color,
                linespacing=1.15)

    for i in range(3):
        box(xs[i], y_top, *top[i], S.BLUE)
        box(xs[i], y_bot, *bot[i], S.RED)
        xa = xs[i] + 0.12
        ax.add_patch(FancyArrowPatch((xa, y_top - 0.03), (xa, y_bot + h + 0.03), arrowstyle="-|>",
                                     mutation_scale=8, color=S.GRAY_DARK, lw=1.0, shrinkA=0, shrinkB=0))
        t, big, small = mid[i]
        ax.text(xa + 0.1, 1.29, t, fontsize=7.5, fontweight="bold", color=S.GRAY_DARK, va="center")
        ax.text(xa + 0.1, 1.05, big, fontsize=12.5, fontweight="bold", color=S.INK, va="center")
        ax.text(xa + 0.1, 0.77, small, fontsize=6.6, color=S.GRAY_DARK, va="center", linespacing=1.15)
    ax.text(0.02, y_top + h / 2, "Same\ncontent", fontsize=8.5, fontweight="bold", color=S.BLUE, va="center",
            linespacing=1.0)
    ax.text(0.02, y_bot + h / 2, "Different\ngrammar", fontsize=8.5, fontweight="bold", color=S.RED, va="center",
            linespacing=1.0)
    _save(fig, "fig_schematic")

# ----------------------------------------------------------------------------------------------------------
# Figure 2: word order across scale at fixed content (H1b)
# ----------------------------------------------------------------------------------------------------------
def fig_h1b(summ, runs, cap):
    import matplotlib.pyplot as plt
    h = summ["confirmatory"]["H1b"]
    sizes = {"un-5mb": 5, "un-50mb": 50, "un-500mb": 500}
    r = runs[runs["arm"].isin(sizes) & (runs["tokenizer"] == "bpe") & ~runs["failed"].astype(bool)].copy()
    r["size"] = r["arm"].map(sizes)

    def desc(v):
        rows = []
        for s, g in r.groupby("size"):
            x = g.loc[g["variant"] == v, "mean_log2_bits"]
            c = g.loc[g["variant"] == "identity", "mean_log2_bits"]
            if len(x) and len(c):
                d, lo, hi = welch(x, c)
                rows.append((s, d, lo, hi, len(x)))
        return pd.DataFrame(rows, columns=["size", "d", "lo", "hi", "n"])

    fig = plt.figure(figsize=(S.TEXT, 2.55), layout="constrained")
    gs = fig.add_gridspec(1, 3, width_ratios=[1.45, 1.0, 1.0])
    A, B, C = (fig.add_subplot(gs[0, i]) for i in range(3))

    # A: cost against data size
    S.sesoi_band(A, label=False)
    A.text(0.98, -S.SESOI_PCT * 0.0 + 0.25, "±5% margin", transform=A.get_yaxis_transform(), ha="right",
           va="bottom", fontsize=S.TICK - 1, color=S.GRAY_DARK)
    az = np.array(sorted(ARZT))
    A.plot(az, 100 * (np.array([ARZT[k] for k in az]) - 1), ls=(0, (4, 2)), color=S.GRAY, marker="s", ms=4,
           mfc="white", mec=S.GRAY, lw=1.1, zorder=2, label="Natural SOV/SVO ratio, other text (Arzt et al.)")

    def conf(per_size):
        return pd.DataFrame([(p["size_mb"], p["est"], *p["ci90"]) for p in per_size],
                            columns=["size", "d", "lo", "hi"])

    series = [
        (conf(h["per_size"]), "Verb-final (primary)", S.RED, "o", "-", True, 4),
        (conf(h["secondary"]["sov"]["per_size"]), "S-O-V-X", S.GRAY_DARK, "o", "--", False, 3),
        (desc("consistent_head_final"), "Consistently head-final", S.RED_LIGHT, "D", "--", False, 3),
        (desc("parsenoise"), "Parse-noise control", S.BLUE, "X", "-", True, 3),
    ]
    off = {0: 1.0, 1: 0.93, 2: 1.07, 3: 1.1}
    for i, (e, lab, col, mk, ls, filled, z) in enumerate(series):
        x = e["size"] * off[i]
        y, lo, hi = S.pct(e["d"]), S.pct(e["lo"]), S.pct(e["hi"])
        A.plot(x, y, ls=ls, color=col, lw=1.4, zorder=z)
        ok = ~np.isnan(lo)
        A.errorbar(x[ok], y[ok], yerr=[(y - lo)[ok], (hi - y)[ok]], fmt="none", ecolor=col, elinewidth=1,
                   capsize=2, zorder=z)
        A.plot(x, y, ls="", marker=mk, ms=5.5 if mk != "X" else 6, color=col,
               mfc=col if filled else "white", mec=col, mew=1.2, zorder=z + 1, label=lab)
    A.set_xscale("log")
    A.set_xticks([5, 50, 500], ["5", "50", "500"])
    A.set_xticks([10, 100, 1000], minor=True)
    A.set_xticklabels(["", "", "1k"], minor=True)
    A.set_xlim(3.8, 1400)
    A.set_ylim(-1.5, 11.8)
    A.set_xlabel("Training text (MB, log scale)")
    A.set_ylabel("Extra bits vs identity (%)")

    # B: graded positive control (local shuffle in a share of sentences)
    S.sesoi_band(B, label=False)
    dose_x = {"identity": 0, "localshuffle_p10": 10, "localshuffle_p25": 25, "localshuffle": 100}
    pos = {0: 0, 10: 1, 25: 2, 100: 3}
    sty = {5: (S.RED_LIGHT, "o", ":"), 50: (S.RED, "s", "--"), 500: (S.RED_DARK, "^", "-")}
    for ps in h["positive_control"]["per_size"]:
        s = ps["size_mb"]
        pts = [(0, 0.0, 0.0, 0.0)] + [(dose_x[q["variant"]], q["est"], *q["ci95"]) for q in ps["doses"]]
        pts = sorted(pts)
        xs = np.array([pos[p[0]] for p in pts], float)
        y = S.pct([p[1] for p in pts])
        col, mk, ls = sty[s]
        B.plot(xs, y, ls=ls, color=col, marker=mk, ms=4.5, mfc=col, mec=col, label=f"{s} MB")
        B.errorbar(xs, y, yerr=[y - S.pct([p[2] for p in pts]), S.pct([p[3] for p in pts]) - y], fmt="none",
                   ecolor=col, elinewidth=0.9, capsize=1.5)
    B.set_xticks([0, 1, 2, 3], ["0", "10", "25", "100"])
    B.set_xlabel("Sentences shuffled (%)")
    B.set_ylabel("Extra bits vs identity (%)")
    B.set_ylim(-1.5, 24)
    B.legend(loc="upper left", title="Training text", handlelength=2.2)

    # C: verb-final against the parse-noise control, and the larger model
    xv, pn = desc("xov"), desc("parsenoise")
    groups = [("5 MB", xv[xv["size"] == 5], pn[pn["size"] == 5], None),
              ("50 MB", xv[xv["size"] == 50], pn[pn["size"] == 50], cap)]
    w = 0.26
    for gi, (lab, a, b, c40) in enumerate(groups):
        bars = [(gi - w, a, S.RED, "", "Verb-final, 10M"), (gi, b, S.BLUE_LIGHT, "////", "Parse noise, 10M")]
        if c40 is not None:
            bars.append((gi + w, c40, S.RED_LIGHT, "....", "Verb-final, 45M (1 seed)"))
        for x, e, col, hatch, name in bars:
            if isinstance(e, dict):
                d, lo, hi = e["d"], np.nan, np.nan
            else:
                d, lo, hi = float(e["d"].iloc[0]), float(e["lo"].iloc[0]), float(e["hi"].iloc[0])
            y = float(S.pct(d))
            C.bar(x, y, w * 0.92, color=col, hatch=hatch, edgecolor=S.INK if hatch else col, lw=0.6,
                  label=name if gi == (1 if c40 is not None and "45M" in name else 0) or (gi == 0 and "45M" not in name) else None)
            if not np.isnan(lo):
                C.errorbar(x, y, yerr=[[y - S.pct(lo)], [S.pct(hi) - y]], fmt="none", ecolor=S.INK, elinewidth=0.9,
                           capsize=2)
    C.axhline(S.SESOI_PCT, color=S.GRAY, lw=0.8, ls=(0, (4, 2)))
    C.text(1.45, S.SESOI_PCT + 0.1, "+5%", ha="right", va="bottom", fontsize=S.TICK - 1, color=S.GRAY_DARK)
    C.set_xticks([0, 1], [g[0] for g in groups])
    C.set_xlim(-0.5, 1.5)
    C.set_ylim(0, 8.2)
    C.set_ylabel("Extra bits vs identity (%)")
    C.legend(loc="upper left", fontsize=S.LEGEND - 0.5, handlelength=1.4, borderaxespad=0.1, labelspacing=0.3)
    S.panel_labels([A, B, C])
    hs = [plt.Line2D([], [], color=col, ls=ls, marker=mk, mfc=col if filled else "white", mec=col, ms=5, label=lab)
          for _, lab, col, mk, ls, filled, _ in series]
    hs.append(plt.Line2D([], [], color=S.GRAY, ls=(0, (4, 2)), marker="s", mfc="white", mec=S.GRAY, ms=4,
                         label="Natural SOV/SVO ratio, other text (Arzt et al.)"))
    fig.legend(handles=hs, loc="outside lower center", ncol=5, handlelength=2.2, columnspacing=0.9,
               handletextpad=0.4, fontsize=S.LEGEND - 0.5)
    _save(fig, "fig_h1b")


# ----------------------------------------------------------------------------------------------------------
# Figure 3: single-feature edits of the New Testament (H4, H2b)
# ----------------------------------------------------------------------------------------------------------
EDIT_LABEL = {
    ("eng", "sov"): "S-O-V order", ("eng", "vso"): "V-S-O order", ("eng", "head_final"): "Head-final clauses",
    ("eng", "gender_add"): "Grammatical gender added", ("eng", "case_pron"): "Case on pronouns",
    ("eng", "case"): "Case on all nouns", ("eng", "xov"): "Rigidly verb-final",
    ("eng", "consistent_head_final"): "Consistently head-final", ("eng", "postpositions"): "Postpositions",
    ("eng", "relcl_pre"): "Prenominal relative clauses", ("eng", "sov_case"): "S-O-V + case on nouns",
    ("eng", "sov_case_pron"): "S-O-V + case on pronouns", ("eng", "vso_case"): "V-S-O + case on nouns",
    ("eng", "prodrop"): "Pronoun dropping", ("eng", "parsenoise"): "Parse-noise control",
    ("hin", "head_initial"): "Head-initial clauses", ("hin", "romanize"): "Romanized script",
    ("hin", "svo"): "S-V-O order", ("hin", "vso"): "V-S-O order", ("hin", "prepositions"): "Prepositions",
    ("hin", "relcl_post"): "Postnominal relative clauses", ("hin", "gender_remove"): "Gender removed",
    ("hin", "ipa"): "IPA transcription", ("hin", "prodrop"): "Pronoun dropping",
    ("tur", "fusionalize"): "Fused suffix chains (H2b)", ("tur", "flexive"): "Stem-dependent endings",
}
SHORT = {"sov": "S-O-V", "vso": "V-S-O", "postpositions": "Postp.", "relcl_pre": "Prenom.\nrel. cl."}


def _role(cls, variant):
    if variant == "parsenoise":
        return "control"
    if "lossy" in cls:
        return "lossy"
    if cls == "confirmatory" or cls.startswith("H2b (separate"):
        return "confirmatory"
    return "exploratory"


ROLE_STYLE = {  # colour, marker, filled, legend
    "confirmatory": (S.RED, "o", True, "Confirmatory edit"),
    "exploratory": (S.GRAY_DARK, "o", False, "Exploratory edit"),
    "lossy": (S.GRAY, "D", False, "Lossy edit (removes information)"),
    "control": (S.BLUE, "X", True, "Parse-noise control"),
}


def fig_edits(summ, pvc):
    import matplotlib.pyplot as plt
    c = summ["confirmatory"]
    rows = []
    for t in c["H4"]["transforms"]:
        s1 = t["step1"]
        rows.append(dict(base=t["base"], variant=t["variant"], role=_role(t["class"], t["variant"]),
                         d=s1["est"], lo=s1["ci90"][0], hi=s1["ci90"][1]))
    h2 = c["H2b"]
    if not any(r["base"] == "tur" and r["variant"] == "fusionalize" for r in rows):
        rows.append(dict(base="tur", variant="fusionalize", role="confirmatory", d=h2["primary"]["est"],
                         lo=h2["primary"]["ci90"][0], hi=h2["primary"]["ci90"][1]))
    e = pd.DataFrame(rows)
    rk = {"confirmatory": 0, "control": 1, "exploratory": 2, "lossy": 3}
    e["rk"] = e["role"].map(rk)

    fig = plt.figure(figsize=(S.TEXT, 4.6), layout="constrained")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.35, 1.0], height_ratios=[1, 1])
    A = fig.add_subplot(gs[:, 0])
    B = fig.add_subplot(gs[0, 1])
    C = fig.add_subplot(gs[1, 1])

    # A: forest plot of final cost, grouped by base text
    y, yt, yl, heads = 0, [], [], []
    for base, title in (("eng", "English"), ("hin", "Hindi"), ("tur", "Turkish")):
        g = e[e["base"] == base].sort_values(["rk", "d"], ascending=[True, False])
        heads.append((y, title))
        y += 1
        for _, row in g.iterrows():
            col, mk, filled, _ = ROLE_STYLE[row["role"]]
            yy = -y
            x, lo, hi = S.pct(row["d"]), S.pct(row["lo"]), S.pct(row["hi"])
            A.plot([lo, hi], [yy, yy], color=col, lw=1.1, zorder=3)
            A.plot(x, yy, marker=mk, ms=5 if mk != "X" else 5.5, color=col, mfc=col if filled else "white",
                   mec=col, mew=1.1, ls="", zorder=4)
            yt.append(yy)
            yl.append(EDIT_LABEL.get((base, row["variant"]), row["variant"]))
            y += 1
        y += 0.4
    S.sesoi_band(A, axis="x", label=False)
    pn = e[e["variant"] == "parsenoise"].iloc[0]
    A.axvline(float(S.pct(pn["d"])), color=S.BLUE, lw=0.8, ls=(0, (2, 2)), zorder=1)
    A.set_yticks(yt, yl, fontsize=S.TICK - 0.5)
    for yy, title in heads:
        A.text(-0.02, -yy, title, transform=A.get_yaxis_transform(), ha="right", va="center", fontweight="bold",
               fontsize=S.TICK + 0.5)
    A.tick_params(axis="y", length=0)
    A.spines["left"].set_visible(False)
    A.set_ylim(-y + 0.6, 0.6)
    A.set_xlim(-3.2, 7.6)
    A.text(S.SESOI_PCT, 1.0, "+5%", transform=A.get_xaxis_transform(), ha="center", va="bottom",
           fontsize=S.TICK - 1, color=S.GRAY_DARK)
    A.set_xlabel("Extra bits vs identity (%), 90% CI")

    # B: changed vs unchanged verses
    reg = {r["variant"]: r for r in pvc["registered"]}
    vs = [v for v in ("sov", "vso", "postpositions", "relcl_pre") if v in reg]
    S.sesoi_band(B, label=False)
    for i, v in enumerate(vs):
        for k, dx, col, filled, lab in (("changed", -0.14, S.RED, True, "Verses the edit changed"),
                                         ("unchanged", 0.14, S.GRAY_DARK, False, "Verses left unchanged")):
            q = reg[v][k]
            yv, lo, hi = S.pct(q["est"]), S.pct(q["lo"]), S.pct(q["hi"])
            B.errorbar(i + dx, yv, yerr=[[yv - lo], [hi - yv]], fmt="o", ms=4.5, color=col,
                       mfc=col if filled else "white", mec=col, elinewidth=1, capsize=1.5,
                       label=lab if i == 0 else None)
    B.set_xticks(range(len(vs)), [SHORT[v] for v in vs], fontsize=S.TICK - 0.5)
    B.set_ylim(-2.2, 5.6)
    B.set_ylabel("Extra bits (%)")
    B.legend(loc="upper right", fontsize=S.LEGEND - 0.5, handletextpad=0.2, borderaxespad=0.1)

    # C: learning speed (normalized AUC) for the seven confirmatory edits, against the registered margin
    conf = [t for t in c["H4"]["transforms"] if t["class"] == "confirmatory"]
    conf.sort(key=lambda t: t["step2"]["est"])
    thr = conf[0]["speed_threshold"]
    C.axvspan(-100 * thr, 100 * thr, color=S.GRAY_BG, lw=0)
    C.axvline(0, color=S.GRAY, lw=0.8)
    for i, t in enumerate(conf):
        s2 = t["step2"]
        x = 100 * s2["est"]
        lo, hi = (100 * s2["ci_holm"][0], 100 * s2["ci_holm"][1]) if "ci_holm" in s2 else (np.nan, np.nan)
        C.plot([lo, hi], [i, i], color=S.RED, lw=1.1)
        C.plot(x, i, "o", color=S.RED, ms=4.5)
    C.set_yticks(range(len(conf)), [("Hindi: " if t["base"] == "hin" else "") + EDIT_LABEL[(t["base"], t["variant"])]
                                    for t in conf], fontsize=S.TICK - 1)
    C.tick_params(axis="y", length=0)
    C.set_xlim(-100 * thr * 1.35, 100 * thr * 1.35)
    C.text(100 * thr, 1.0, "margin", transform=C.get_xaxis_transform(), ha="center", va="bottom",
           fontsize=S.TICK - 1.5, color=S.GRAY_DARK)
    C.text(-100 * thr, 1.0, "margin", transform=C.get_xaxis_transform(), ha="center", va="bottom",
           fontsize=S.TICK - 1.5, color=S.GRAY_DARK)
    C.set_xlabel("Δ normalized learning-curve area (×100)")
    S.panel_labels([A, B, C])
    handles = [plt.Line2D([], [], ls="", marker=ROLE_STYLE[k][1], color=ROLE_STYLE[k][0],
                          mfc=ROLE_STYLE[k][0] if ROLE_STYLE[k][2] else "white", mec=ROLE_STYLE[k][0], ms=5,
                          label=ROLE_STYLE[k][3]) for k in ("confirmatory", "control", "exploratory", "lossy")]
    fig.legend(handles=handles, loc="outside lower center", ncol=4, columnspacing=1.0, handletextpad=0.3)
    _save(fig, "fig_edits")


# ----------------------------------------------------------------------------------------------------------
# Figure 4: fifty languages on content-parallel text
# ----------------------------------------------------------------------------------------------------------
def _order_scatter(ax, x, y, langs, lang_order, s=16):
    for k in ("SVO", "SOV", "other"):
        m = np.array([order_class(lang_order.get(l)) == k for l in langs])
        col, mk, lab = S.ORDER_STYLE[k]
        ax.scatter(np.asarray(x)[m], np.asarray(y)[m], s=s, marker=mk, color=col, edgecolor="white", lw=0.5,
                   label=lab, zorder=3)


def _label(ax, pts, dx=4, dy=2):
    for name, x, y in pts:
        ax.annotate(name, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=S.TICK - 1.5,
                    color=S.GRAY_DARK)


def fig_languages(seed, langs, cs, fp):
    import matplotlib.pyplot as plt
    lo = dict(zip(langs["lang"], langs["word_order"]))
    main = set(langs["lang"])
    m = seed[seed["metric"] == "mean_log2_bits"]
    bpe = m[(m["arm"] == "bible") & (m["tokenizer"] == "bpe")].set_index("lang")["mean"]
    ng = m[m["arm"] == "bible-ngram-char"].set_index("lang")["mean"]
    d = pd.concat([bpe.rename("nn"), ng.rename("ng")], axis=1).dropna()
    d = d[d.index.isin(main)]

    fig = plt.figure(figsize=(S.TEXT, 4.9), layout="constrained")
    gs = fig.add_gridspec(2, 2)
    A, B, C, D = (fig.add_subplot(gs[i // 2, i % 2]) for i in range(4))

    # A: neural against a character 5-gram
    _order_scatter(A, d["ng"], d["nn"], d.index, lo)
    lim = [min(d.min()) - 0.05, max(d.max()) + 0.05]
    A.plot(lim, lim, color=S.GRAY, lw=0.8, ls=(0, (4, 2)), zorder=1)
    A.text(lim[1] - 0.02, lim[1] - 0.06, "equal", rotation=38, ha="right", va="top", fontsize=S.TICK - 1.5,
           color=S.GRAY_DARK)
    rho = d["nn"].rank().corr(d["ng"].rank())
    A.text(0.03, 0.97, f"Spearman ρ = {rho:.2f}\n{len(d)} languages", transform=A.transAxes, va="top",
           fontsize=S.TICK - 0.5)
    far = (d["nn"] - d["ng"]).sort_values()
    for l in list(far.index[-3:]):
        A.annotate(NAMES.get(l, l), (d.loc[l, "ng"], d.loc[l, "nn"]), xytext=(4, 3), textcoords="offset points",
                   ha="left", va="bottom", fontsize=S.TICK - 1.5, color=S.GRAY_DARK)
    _label(A, [(NAMES.get(far.index[0], far.index[0]), d.loc[far.index[0], "ng"], d.loc[far.index[0], "nn"])])
    A.set_xlabel("Character 5-gram (log$_2$ bits per verse)")
    A.set_ylabel("Neural BPE (log$_2$ bits/verse)")

    # B: same verses, different lengths: bytes against bits
    pl = pd.DataFrame(cs["A"]["per_language"]).T
    pl = pl[pl.index.isin(main)]
    bx, by = pl["bytes"].astype(float) / 1e3, pl["bits"].astype(float) / 1e3
    _order_scatter(B, bx, by, pl.index, lo)
    B.set_xscale("log")
    B.set_yscale("log")
    gx = np.geomspace(bx.min() * 0.9, bx.max() * 1.1, 50)
    mx, my = np.exp(np.log(bx).mean()), np.exp(np.log(by).mean())
    el = cs["A"]["elasticity"]
    B.plot(gx, my * (gx / mx) ** el, color=S.RED, lw=1.2, zorder=2)
    B.plot(gx, my * (gx / mx) ** 1.0, color=S.GRAY, lw=0.9, ls=(0, (4, 2)), zorder=1)
    B.set_ylim(by.min() * 0.75, by.max() * 1.35)
    B.text(0.97, 0.05, f"fitted slope {el:.2f} (red)", transform=B.transAxes, ha="right", va="bottom",
           fontsize=S.TICK - 1.5, color=S.RED)
    B.text(mx * 1.25, my * 1.25 * 1.12, "slope 1", ha="left", va="bottom", fontsize=S.TICK - 1.5, color=S.GRAY_DARK,
           rotation=0)
    from matplotlib.ticker import FuncFormatter, NullFormatter
    B.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    B.xaxis.set_minor_formatter(NullFormatter())
    B.set_xticks([100, 200, 300])
    B.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    B.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: f"{v:g}" if v in (140, 200) else ""))
    B.set_xlabel("Test set size (kB of UTF-8, log scale)")
    B.set_ylabel("Code length (kbit, log scale)")

    # C: variance decomposition of per-verse cost
    E = cs["E"]
    bars = [("UTF-8 bytes", cs["B"]["bytes_split"]), ("Byte 5-gram", E["bible-ngram"]),
            ("Char. 5-gram", E["bible-ngram-char"]), ("Neural, bytes", E["neural_byte"]),
            ("Neural, BPE", cs["B"])]
    parts = [("verse", S.GRAY_LIGHT, "", "Verse (content)"), ("language", S.RED, "", "Language"),
             ("interaction", S.BLUE_LIGHT, "////", "Language × verse")]
    for i, (lab, b) in enumerate(bars):
        left = 0
        for k, col, hatch, name in parts:
            v = 100 * b[k]
            C.barh(i, v, left=left, color=col, hatch=hatch, edgecolor="white" if not hatch else S.INK, lw=0.5,
                   label=name if i == 0 else None, height=0.68)
            if v > 6:
                C.text(left + v / 2, i, f"{v:.0f}", ha="center", va="center", fontsize=S.TICK - 1.5,
                       color="white" if k == "language" else S.INK)
            left += v
    C.set_yticks(range(len(bars)), [b[0] for b in bars])
    C.tick_params(axis="y", length=0)
    C.set_xlim(0, 100)
    C.set_xlabel("Share of variance in per-verse cost (%)")
    C.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=S.LEGEND - 0.5, handlelength=1.2,
             columnspacing=0.8)

    # D: whose pattern is it? fingerprint correlations
    b = fp["bpe"]
    cats = [("Same text,\nother script", [t["r"] for t in b["script"]], S.GRAY_DARK, "s"),
            ("Same language,\nother translation", [t["r"] for t in b["translation"]], S.RED, "o")]
    rng = np.random.default_rng(1)
    for i, (lab, vals, col, mk) in enumerate(cats):
        xs = i + rng.uniform(-0.12, 0.12, len(vals))
        D.scatter(xs, vals, s=20, color=col, marker=mk, edgecolor="white", lw=0.5, zorder=3)
    ol = b["other_languages"]
    D.plot([2, 2], [ol["q05"], ol["q95"]], color=S.BLUE, lw=2.5, solid_capstyle="butt", alpha=0.55)
    D.plot(2, ol["median"], marker="_", ms=14, mew=2, color=S.BLUE)
    for t in b["translation"]:
        if t["r"] > 0.14:
            D.annotate(NAMES.get(t["a"], t["a"]), (1 + 0.14, t["r"]), fontsize=S.TICK - 1.5, va="center",
                       color=S.GRAY_DARK)
    D.set_xticks([0, 1, 2], [c[0] for c in cats] + ["Different\nlanguages"], fontsize=S.TICK - 0.5)
    D.set_xlim(-0.5, 2.5)
    D.set_ylim(-0.2, 1.05)
    D.axhline(0, color=S.GRAY, lw=0.8)
    D.set_ylabel("Correlation of verse-level\nresidual pattern (r)")
    S.panel_labels([A, B, C, D])
    h, l = A.get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=3, title="Dominant word order (A, B)")
    _save(fig, "fig_languages")


# ----------------------------------------------------------------------------------------------------------
# Appendix figures
# ----------------------------------------------------------------------------------------------------------
def fig_rankings(seed, langs, rs):
    import matplotlib.pyplot as plt
    lo = dict(zip(langs["lang"], langs["word_order"]))
    m = seed[seed["metric"] == "mean_log2_bits"]
    bpe = m[(m["arm"] == "bible") & (m["tokenizer"] == "bpe")].set_index("lang")
    bpe = bpe[bpe.index.isin(set(langs["lang"]))]
    byte = m[(m["arm"] == "bible") & (m["tokenizer"] == "byte")].set_index("lang")["mean"]
    ng = m[m["arm"] == "bible-ngram-char"].set_index("lang")["mean"]
    pr = pd.DataFrame(rs["A"]["verse+seed"]["per_lang"]).set_index("lang")
    order = bpe["mean"].sort_values().index[::-1]
    fig, (A, B) = plt.subplots(1, 2, figsize=(S.TEXT, 7.6), layout="constrained", sharey=True,
                               gridspec_kw=dict(width_ratios=[1.5, 1]))
    yy = np.arange(len(order))
    for i, l in enumerate(order):
        col, mk, _ = S.ORDER_STYLE[order_class(lo.get(l))]
        A.plot([ng.get(l, np.nan)], [i], marker="|", ms=7, color=S.GRAY, mew=1.2, ls="", zorder=2)
        A.plot([bpe.loc[l, "mean"]], [i], marker=mk, ms=5, color=col, mec="white", mew=0.4, ls="", zorder=3)
        if l in pr.index:
            B.plot([pr.loc[l, "lo90"], pr.loc[l, "hi90"]], [i, i], color=col, lw=2.2, alpha=0.6, solid_capstyle="butt")
            B.plot(pr.loc[l, "rank"], i, marker=mk, ms=4.5, color=col, mec="white", mew=0.4)
    A.set_yticks(yy, [NAMES.get(l, l) for l in order], fontsize=S.TICK - 1)
    A.tick_params(axis="y", length=0)
    A.set_ylim(-0.7, len(order) - 0.3)
    A.set_xlabel("Mean log$_2$ bits per held-out verse")
    B.set_xlabel("Rank (1 = fewest bits), 90% interval")
    B.invert_xaxis()
    B.set_xlim(51, 0)
    handles = [plt.Line2D([], [], ls="", marker=S.ORDER_STYLE[k][1], color=S.ORDER_STYLE[k][0], ms=5,
                          label=S.ORDER_STYLE[k][2]) for k in ("SVO", "SOV", "other")]
    handles.append(plt.Line2D([], [], ls="", marker="|", color=S.GRAY, ms=7, mew=1.2, label="Character 5-gram"))
    fig.legend(handles=handles, loc="outside lower center", ncol=4)
    S.panel_labels([A, B])
    _save(fig, "fig_rankings")


def fig_dynamics(seed, curves, langs, rs):
    import matplotlib.pyplot as plt
    lo = dict(zip(langs["lang"], langs["word_order"]))
    main = set(langs["lang"])
    fig = plt.figure(figsize=(S.TEXT, 2.5), layout="constrained")
    gs = fig.add_gridspec(1, 3)
    A, B, C = (fig.add_subplot(gs[0, i]) for i in range(3))
    cv = curves[(curves["arm"] == "bible") & (curves["tokenizer"] == "bpe") & curves["lang"].isin(main)]
    cv = cv[cv["frac"] > 0]
    for l, g in cv.groupby("lang"):
        k = order_class(lo.get(l))
        col = S.ORDER_STYLE[k][0]
        A.plot(g["frac"] * 100, g["y"], color=col, lw=0.6, alpha=0.75,
               ls="-" if k != "other" else (0, (3, 1.5)))
    A.set_xlabel("Training completed (%)")
    A.set_ylabel("Bits per held-out verse")
    handles = [plt.Line2D([], [], color=S.ORDER_STYLE[k][0], lw=1.2, ls="-" if k != "other" else (0, (3, 1.5)),
                          label=k if k != "other" else "other") for k in ("SVO", "SOV", "other")]
    A.legend(handles=handles, loc="upper right", fontsize=S.LEGEND - 0.5)
    pe = pd.DataFrame(rs["C"]["per_epoch"])
    pe = pe[pe["frac"] > 0]
    bd = pd.DataFrame(rs["D"]["budgets"])
    B.plot(pe["frac"] * 100, pe["rho"], color=S.RED, marker="o", ms=3.5, label="Same share of training")
    B.plot(bd["share"] * 100, bd["rho_vs_final"], color=S.BLUE, marker="s", ms=3.5, ls="--",
           label="Same bytes seen")
    B.set_ylim(0.7, 1.01)
    B.set_xlabel("Training completed (%)")
    B.set_ylabel("Spearman ρ with final ranking")
    B.legend(loc="lower right", fontsize=S.LEGEND - 0.5)
    m = seed[seed["metric"] == "mean_log2_bits"]
    a = m[(m["arm"] == "bible") & (m["tokenizer"] == "bpe")].set_index("lang")["mean"]
    b = m[(m["arm"] == "bible") & (m["tokenizer"] == "byte")].set_index("lang")["mean"]
    d = pd.concat([a.rename("bpe"), b.rename("byte")], axis=1).dropna()
    d = d[d.index.isin(main)]
    _order_scatter(C, d["bpe"], d["byte"], d.index, lo, s=14)
    rho = d["bpe"].rank().corr(d["byte"].rank())
    C.text(0.03, 0.97, f"ρ = {rho:.2f}", transform=C.transAxes, va="top", fontsize=S.TICK - 0.5)
    C.set_xlabel("BPE (log$_2$ bits per verse)")
    C.set_ylabel("Bytes (log$_2$ bits per verse)")
    S.panel_labels([A, B, C])
    _save(fig, "fig_dynamics")


def fig_scale(seed, langs):
    import matplotlib.pyplot as plt
    m = seed[seed["metric"] == "mean_log2_bits"].copy()
    fig = plt.figure(figsize=(S.TEXT, 2.6), layout="constrained")
    gs = fig.add_gridspec(1, 3)
    A, B, C = (fig.add_subplot(gs[0, i]) for i in range(3))

    def slope(ax, arms, labels):
        t = m[m["arm"].isin(arms) & ~m["lang"].str.startswith("eng-cf")]
        t = t.pivot_table(index="lang", columns="arm", values="mean")[arms].dropna()
        t = t.sub(t.mean(axis=0), axis=1)  # centre each size: the ranking, not the level
        t = t.sort_values(arms[-1])
        span = float(t.values.max() - t.values.min())
        ys, last = [], None
        for v in t[arms[-1]].values:   # spread the end labels so they do not overlap
            y = v if last is None else max(v, last + 0.075 * span)
            ys.append(y)
            last = y
        for i, ((l, row), yl) in enumerate(zip(t.iterrows(), ys)):
            col = S.CATEGORICAL[i % len(S.CATEGORICAL)]
            ax.plot(range(len(arms)), row.values, color=col, marker="o", ms=3.5, lw=1.1)
            ax.text(len(arms) - 1 + 0.1, yl, NAMES.get(l, l), va="center", fontsize=S.TICK - 1.5, color=col)
        ax.set_xticks(range(len(arms)), labels)
        ax.set_xlim(-0.15, len(arms) - 1 + 0.75)
        ax.set_ylabel("log$_2$ bits, centred per size")
        ax.invert_yaxis()
    slope(A, ["un-5mb", "un-50mb", "un-500mb"], ["5 MB", "50 MB", "500 MB\n(1 seed)"])
    A.set_title("UN, six languages", fontsize=S.TICK, loc="right", color=S.GRAY_DARK)
    slope(B, ["os-5mb", "os-smax"], ["5 MB", "15 MB"])
    B.set_title("OpenSubtitles, ten languages", fontsize=S.TICK, loc="right", color=S.GRAY_DARK)
    os_ = m[m["arm"] == "os-5mb"].set_index("lang")["mean"]
    bi = m[(m["arm"] == "bible") & (m["tokenizer"] == "bpe")].set_index("lang")["mean"]
    d = pd.concat([os_.rename("os"), bi.rename("bible")], axis=1).dropna()
    lo = dict(zip(langs["lang"], langs["word_order"]))
    _order_scatter(C, d["bible"], d["os"], d.index, lo, s=18)
    _label(C, [(NAMES.get(l, l), d.loc[l, "bible"], d.loc[l, "os"]) for l in d.index], dx=3, dy=1)
    rho = d["os"].rank().corr(d["bible"].rank())
    C.set_title(f"Spearman ρ = {rho:.2f}, {len(d)} languages", fontsize=S.TICK, loc="right", color=S.GRAY_DARK)
    C.margins(x=0.25, y=0.12)
    C.set_xlabel("Bible (log$_2$ bits per verse)")
    C.set_ylabel("OpenSubtitles 5 MB\n(log$_2$ bits per line)")
    S.panel_labels([A, B, C])
    _save(fig, "fig_scale")


def fig_cf_per_verse(verses):
    import matplotlib.pyplot as plt
    v = verses[verses["changed"] == 1]
    vs = [x for x in ("sov", "vso", "postpositions") if x in set(v["variant"])]
    fig, axes = plt.subplots(1, len(vs), figsize=(S.TEXT, 2.3), layout="constrained", sharey=True)
    for ax, name in zip(axes, vs):
        g = v[v["variant"] == name].dropna(subset=["dl_change_per_word", "cost"])
        stable = g["alt_same"].astype(bool) if "alt_same" in g else np.ones(len(g), bool)
        ax.scatter(g.loc[stable, "dl_change_per_word"], g.loc[stable, "cost"], s=5, color=S.GRAY, alpha=0.6,
                   lw=0, label="parse-stable verse")
        ax.scatter(g.loc[~stable, "dl_change_per_word"], g.loc[~stable, "cost"], s=7, marker="x", color=S.RED,
                   lw=0.6, alpha=0.8, label="parse-sensitive verse")
        k, b0 = np.polyfit(g["dl_change_per_word"], g["cost"], 1)
        xs = np.linspace(g["dl_change_per_word"].quantile(0.01), g["dl_change_per_word"].quantile(0.99), 20)
        ax.plot(xs, b0 + k * xs, color=S.INK, lw=1.1)
        ax.axhline(0, color=S.GRAY, lw=0.7)
        ax.set_title({"sov": "S-O-V", "vso": "V-S-O", "postpositions": "Postpositions"}[name], fontsize=S.TICK,
                     loc="right", color=S.GRAY_DARK)
        ax.set_xlabel("Δ dependency length per word")
        ax.set_ylim(-0.6, 0.8)
    axes[0].set_ylabel("Per-verse cost (log$_2$ bits)")
    axes[0].legend(loc="upper left", fontsize=S.LEGEND - 0.5, markerscale=1.5)
    S.panel_labels(axes)
    _save(fig, "fig_cf_per_verse")


# ----------------------------------------------------------------------------------------------------------
def progress_analysis(tmp: Path) -> Path:
    subprocess.run(["git", "-C", str(REPO), "fetch", "-q", "origin", "progress"], check=False)
    tar = subprocess.run(["git", "-C", str(REPO), "archive", "origin/progress", "interim"], check=True,
                         capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=tar, check=True)
    return tmp / "interim" / "analysis"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--analysis", type=Path, help="analysis build directory (default: progress branch)")
    ap.add_argument("--only", nargs="*", help="figure names to draw (default: all)")
    a = ap.parse_args(argv)
    tmp = None
    if a.analysis is None:
        tmp = tempfile.TemporaryDirectory()
        a.analysis = progress_analysis(Path(tmp.name))
    S.apply()
    t = a.analysis / "tables"
    summ = json.loads((a.analysis / "summary.json").read_text())
    runs = pd.read_csv(t / "runs.csv")
    seed = pd.read_csv(t / "seed_summary.csv")
    langs = pd.read_csv(t / "languages_used.csv")
    curves = pd.read_csv(t / "curves_seed_mean.csv")
    NAMES.update(dict(zip(langs["lang"], langs["name"])))
    NAMES.update({"cmn": "Mandarin", "arb": "Arabic", "pes": "Persian", "swh": "Swahili", "plt": "Malagasy",
                  "aii": "Assyrian", "ipk": "Iñupiaq", "quc": "K'iche'", "quy": "Quechua", "gug": "Guarani",
                  "azj": "Azerbaijani", "tpi": "Tok Pisin", "mri": "Māori", "ory": "Odia"})
    cap = summ.get("capacity") or []
    cap = cap[0] if cap else None
    pvc = json.loads((REPO / "results/counterfactual/per_verse_cost/summary.json").read_text())
    verses = pd.read_csv(REPO / "results/counterfactual/per_verse_cost/verses.csv")
    cs = json.loads((FIGDATA / "content_share.json").read_text())
    fp = json.loads((FIGDATA / "fingerprint.json").read_text())
    rs = json.loads((FIGDATA / "rank_stability.json").read_text())
    jobs = {
        "fig_schematic": fig_schematic,
        "fig_h1b": lambda: fig_h1b(summ, runs, cap),
        "fig_edits": lambda: fig_edits(summ, pvc),
        "fig_languages": lambda: fig_languages(seed, langs, cs, fp),
        "fig_rankings": lambda: fig_rankings(seed, langs, rs),
        "fig_dynamics": lambda: fig_dynamics(seed, curves, langs, rs),
        "fig_scale": lambda: fig_scale(seed, langs),
        "fig_cf_per_verse": lambda: fig_cf_per_verse(verses),
    }
    for name, job in jobs.items():
        if not a.only or name in a.only:
            job()
    (OUT / "FONT").write_text(f"paper/figures.py font: {S.FONT_USED}\n")
    if tmp:
        tmp.cleanup()


if __name__ == "__main__":
    main()
