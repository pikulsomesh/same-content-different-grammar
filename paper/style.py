"""One figure style for every figure in the paper (arXiv and NeurIPS builds) and the results site.

Adapted from the Open-Weight Model Atlas figure guide (paper/style.py there), so both projects read as
one hand:
  * seaborn "paper"/"ticks" on matplotlib, one palette: deep red (hero), blue (contrast), grays (context).
  * The palette is not colorblind-safe, so colour is always paired with a second cue (marker, fill,
    line style or a direct label), and figures are checked in grayscale (pdftoppm -gray).
  * Font: Helvetica Neue -> Helvetica -> Arial -> Liberation Sans (Arial-metric fallback). TrueType embedding.
  * Print sizes: ticks 9 pt (8 in dense panels), axis labels 10-11 pt, legend 8-9 pt, panel letters 11 pt bold.
  * Designed at final print size: TEXT = 6.5 in (full text width of the 1-inch-margin arXiv layout;
    NeurIPS text width is 5.5 in and LaTeX scales by at most 0.85 there). Never scaled up.
  * Panel labels: bold uppercase A, B, C (no parentheses) at the top-left corner of each panel block.

Fixed meanings across every figure:
  * Evidence role by marker fill: confirmatory (registered primary) filled; secondary/exploratory open.
  * Word order: SOV red circle, SVO blue square, other orders gray triangle.
  * Controls: parse-noise control blue with an x marker; the equivalence band (+-5%) light gray.
"""
from __future__ import annotations

import sys

TEXT, HALF = 6.3, 3.03           # inches: ACL \textwidth and \columnwidth
TICK, LABEL, LEGEND, PANEL = 8, 9, 7.5, 11
FONT_PREFERENCE = ["Helvetica Neue", "Helvetica", "Arial", "Liberation Sans"]

RED, RED_DARK, RED_LIGHT = "#A31F34", "#750014", "#D88A96"
GRAY_DARK, GRAY, GRAY_LIGHT, GRAY_BG = "#4B4B4B", "#8A8B8C", "#C2C0BF", "#EDEDED"
BLUE, BLUE_LIGHT = "#1F5A96", "#8FB3D9"
INK = "#222222"
CATEGORICAL = [RED, BLUE, GRAY_DARK, RED_LIGHT, BLUE_LIGHT, GRAY, RED_DARK, GRAY_LIGHT]

ORDER_STYLE = {  # word order -> (colour, marker, label)
    "SOV": (RED, "o", "SOV"),
    "SVO": (BLUE, "s", "SVO"),
    "other": (GRAY, "^", "VSO, VOS or no dominant order"),
}
SESOI_PCT = 100 * (2 ** 0.070 - 1)   # the +-0.070 log2 bound is +-4.97% in bits

FONT_USED = None


def pct(d):
    """log2-bits difference -> percent change in bits."""
    import numpy as np
    return 100.0 * (np.power(2.0, np.asarray(d, dtype=float)) - 1.0)


def pick_font():
    from matplotlib import font_manager as fm
    have = {f.name for f in fm.fontManager.ttflist}
    for name in FONT_PREFERENCE:
        if name in have:
            return name
    return "DejaVu Sans"


def apply():
    global FONT_USED
    import matplotlib
    matplotlib.use("Agg")
    import seaborn as sns
    FONT_USED = pick_font()
    sns.set_theme(context="paper", style="ticks", palette=CATEGORICAL, font=FONT_USED, rc={
        "font.size": TICK, "axes.labelsize": LABEL, "axes.titlesize": LABEL, "xtick.labelsize": TICK,
        "ytick.labelsize": TICK, "legend.fontsize": LEGEND, "legend.title_fontsize": LEGEND,
        "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
        "xtick.major.size": 3, "ytick.major.size": 3, "lines.linewidth": 1.4, "lines.markersize": 5,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
        "savefig.dpi": 300, "legend.frameon": False, "axes.titleweight": "normal", "hatch.linewidth": 0.6,
        "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "text.color": INK,
    })
    if FONT_USED not in FONT_PREFERENCE[:2]:
        print(f"[style] Helvetica not installed; using {FONT_USED}", file=sys.stderr)
    return FONT_USED


def panel_labels(axes, letters=None):
    """Bold A, B, C at the top-left corner of each panel's full rectangle (axes plus tick and axis labels)."""
    axes = list(axes)
    if not axes:
        return
    fig = axes[0].figure
    letters = letters or [chr(65 + i) for i in range(len(axes))]
    titles = [ax.set_title(l, loc="left", fontsize=PANEL, fontweight="bold", color=INK, pad=5)
              for l, ax in zip(letters, axes)]
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    for ax, t in zip(axes, titles):
        t.set_visible(False)
        x0 = ax.get_tightbbox(r).x0
        t.set_visible(True)
        t.set_x(ax.transAxes.inverted().transform((x0, 0))[0])
        t.set_ha("left")


def sesoi_band(ax, axis="y", label=True):
    """The registered +-5% equivalence band (light gray) and the zero line."""
    span = ax.axhspan if axis == "y" else ax.axvspan
    line = ax.axhline if axis == "y" else ax.axvline
    span(-SESOI_PCT, SESOI_PCT, color=GRAY_BG, lw=0, zorder=0)
    line(0, color=GRAY, lw=0.8, zorder=1)
    if label:
        if axis == "y":
            ax.text(0.99, SESOI_PCT, "±5% margin", transform=ax.get_yaxis_transform(), ha="right", va="bottom",
                    fontsize=TICK - 1, color=GRAY_DARK)
        else:
            ax.text(SESOI_PCT, 1.0, "+5%", transform=ax.get_xaxis_transform(), ha="center", va="bottom",
                    fontsize=TICK - 1, color=GRAY_DARK)
