"""Exploratory probe: how much of a model's per-verse cost is the content, and how much is the language?

Not part of the registered analysis, and not a gate computation. Reads only committed per-verse scores
(results/bible/<lang>/{bpe,byte}/seed*/verse_bits.tsv, results/bible-ngram-char/, results/bible-ngram/)
and data/bible/{verse_meta.csv,covariates.csv}. No corpus build, no training, CPU only (a few seconds).

Sections (outcome: bits per held-out verse, final checkpoint, seed mean; 673 verses):

A. Bytes vs bits per language. Total test-set UTF-8 bytes vary several-fold across languages; total model bits
   vary far less. Reports max/min ratio, CV, and the log-log elasticity of total bits on total bytes, with a
   bootstrap CI over languages.
B. Two-way decomposition of y[l, v] = log2 bits (language x verse, complete and balanced): shares of the total
   sum of squares for verse (content), language, and interaction, with verse-bootstrap 90% CIs, the part of the
   interaction expected from seed noise alone, and the same split for log2 bytes (how much the *text length*
   depends on the language) as a contrast.
C. Length vs content. How much of the verse term is explained by the verse's English word count, and whether
   the language-centred per-verse difficulty still agrees across languages after removing length (pairwise r).
D. What the interaction is. Within each language, regress the interaction on the byte interaction (how much
   longer this translation made this verse than usual) and on proper-noun and divine-name density, and report
   the share of interaction SS explained. Per-language interaction size vs script and translation style, and
   the rank-1 (SVD) share.
E. The same on neural byte runs (languages with byte runs, against BPE on the same languages) and on the
   char and byte 5-gram baselines (is it a property of the neural model or of the text?).

    python scripts/content_share_probe.py [--json build/content_share_probe.json] [--figure build/figures]

See docs/exploratory-content-share.md.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
META = ROOT / "data" / "bible"
CONTROLS = {"arb-latn", "uig-latn"}  # same text, second script: excluded from the 50-language analysis
N_BOOT = 1000


# ---------------------------------------------------------------------------------------------- loading
def load_runs(arm: str, lang: str, tok: str) -> list[dict[str, tuple[float, int]]]:
    runs = []
    for p in sorted((RES / arm / lang / tok).glob("seed*/verse_bits.tsv")):
        with p.open() as f:
            runs.append({r["verse_id"]: (float(r["bits"]), int(r["bytes"])) for r in csv.DictReader(f, delimiter="\t")})
    return runs


def matrix(arm: str, tok: str, langs: list[str] | None = None, min_seeds: int = 1):
    """Return (langs, verses, logbits [L,V] seed mean of log2 bits, bits [L,V] seed mean, bytes [L,V],
    seed_var_of_mean [L,V])."""
    if langs is None:
        langs = sorted(p.name for p in (RES / arm).iterdir() if p.is_dir() and p.name not in CONTROLS)
    data = {}
    for lang in langs:
        runs = load_runs(arm, lang, tok)
        if len(runs) >= min_seeds:
            data[lang] = runs
    langs = sorted(data)
    if not langs:
        return None
    verses = sorted(set.intersection(*(set(r) for runs in data.values() for r in runs)))
    L, V = len(langs), len(verses)
    lb, bits, byt, nvar = (np.zeros((L, V)) for _ in range(4))
    for i, lang in enumerate(langs):
        runs = data[lang]
        b = np.array([[r[v][0] for v in verses] for r in runs])  # seeds x V
        lb[i] = np.log2(b).mean(0)
        bits[i] = b.mean(0)
        byt[i] = [runs[0][v][1] for v in verses]
        nvar[i] = np.log2(b).var(0, ddof=1) / len(runs) if len(runs) > 1 else np.nan
    return dict(langs=langs, verses=verses, logbits=lb, bits=bits, bytes=byt, noise=nvar)


def verse_meta() -> dict[str, dict[str, float]]:
    with (META / "verse_meta.csv").open() as f:
        return {r["verse_id"]: {k: float(v) for k, v in r.items() if k != "verse_id"} for r in csv.DictReader(f)}


def covariates() -> dict[str, dict[str, str]]:
    with (META / "covariates.csv").open() as f:
        return {r["lang"]: r for r in csv.DictReader(f)}


# ---------------------------------------------------------------------------------------------- stats
def ols_slope(x: np.ndarray, y: np.ndarray) -> float:
    x = x - x.mean()
    return float((x * (y - y.mean())).sum() / (x * x).sum())


def r2(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.corrcoef(x, y)[0, 1] ** 2)


def decompose(y: np.ndarray) -> dict[str, float]:
    """Balanced two-way decomposition of the total SS of y [L, V] (one cell per language x verse)."""
    g = y.mean()
    row = y.mean(1, keepdims=True)
    col = y.mean(0, keepdims=True)
    L, V = y.shape
    ss_l = V * ((row - g) ** 2).sum()
    ss_v = L * ((col - g) ** 2).sum()
    inter = y - row - col + g
    ss_i = (inter ** 2).sum()
    tot = ss_l + ss_v + ss_i
    return dict(verse=ss_v / tot, language=ss_l / tot, interaction=ss_i / tot, ss_total=float(tot),
                ss_interaction=float(ss_i))


def boot_shares(y: np.ndarray, rng: np.random.Generator) -> dict[str, list[float]]:
    V = y.shape[1]
    out = {"verse": [], "language": [], "interaction": []}
    for _ in range(N_BOOT):
        d = decompose(y[:, rng.integers(0, V, V)])
        for k in out:
            out[k].append(d[k])
    return {k: [float(np.quantile(v, 0.05)), float(np.quantile(v, 0.95))] for k, v in out.items()}


def interaction(y: np.ndarray) -> np.ndarray:
    return y - y.mean(1, keepdims=True) - y.mean(0, keepdims=True) + y.mean()


def centred(y: np.ndarray) -> np.ndarray:
    return y - y.mean(1, keepdims=True)


def pairwise_r(z: np.ndarray) -> dict[str, float]:
    c = np.corrcoef(z)
    off = c[~np.eye(len(c), dtype=bool)]
    return dict(median=float(np.median(off)), min=float(off.min()), max=float(off.max()), mean=float(off.mean()))


def within_lang_r2(target: np.ndarray, preds: list[np.ndarray]) -> float:
    """Share of sum(target^2) explained by per-language OLS on preds (each [L, V]); target is centred per row."""
    resid_ss = 0.0
    for i in range(target.shape[0]):
        X = np.column_stack([np.ones(target.shape[1])] + [p[i] for p in preds])
        beta, *_ = np.linalg.lstsq(X, target[i], rcond=None)
        resid_ss += ((target[i] - X @ beta) ** 2).sum()
    return 1.0 - resid_ss / (target ** 2).sum()


# ---------------------------------------------------------------------------------------------- sections
def section_a(m: dict, rng: np.random.Generator) -> dict:
    tb = m["bytes"].sum(1)
    tbits = m["bits"].sum(1)
    lx, ly = np.log2(tb), np.log2(tbits)
    slope = ols_slope(lx, ly)
    L = len(tb)
    boots = []
    for _ in range(N_BOOT):
        i = rng.integers(0, L, L)
        if np.ptp(lx[i]) > 0:
            boots.append(ols_slope(lx[i], ly[i]))
    cv = lambda a: float(a.std(ddof=1) / a.mean())
    return dict(
        n_languages=L,
        bytes_ratio=float(tb.max() / tb.min()), bits_ratio=float(tbits.max() / tbits.min()),
        bytes_cv=cv(tb), bits_cv=cv(tbits),
        elasticity=slope, elasticity_ci90=[float(np.quantile(boots, 0.05)), float(np.quantile(boots, 0.95))],
        r_logbits_logbytes=float(np.corrcoef(lx, ly)[0, 1]),
        per_language={l: dict(bytes=int(b), bits=float(t), bits_per_byte=float(t / b))
                      for l, b, t in zip(m["langs"], tb, tbits)},
    )


def section_b(m: dict, rng: np.random.Generator) -> dict:
    y = m["logbits"]
    d = decompose(y)
    d["ci90"] = boot_shares(y, rng)
    L, V = y.shape
    if not np.isnan(m["noise"]).any():
        # expected interaction SS from seed noise alone: (L-1)(V-1)/(LV) * sum of cell noise variances
        noise_ss = (L - 1) * (V - 1) / (L * V) * m["noise"].sum()
        d["interaction_noise_share_of_interaction"] = float(noise_ss / d["ss_interaction"])
        d["interaction_reliable_share_of_total"] = float((d["ss_interaction"] - noise_ss) / d["ss_total"])
    bytes_d = decompose(np.log2(m["bytes"]))
    d["bytes_split"] = {k: bytes_d[k] for k in ("verse", "language", "interaction")}
    d["bytes_split"]["ci90"] = boot_shares(np.log2(m["bytes"]), rng)
    return d


def section_c(m: dict, meta: dict) -> dict:
    y = m["logbits"]
    words = np.log2(np.array([meta[v]["n_words"] for v in m["verses"]]))
    col = y.mean(0) - y.mean()
    xbytes = centred(np.log2(m["bytes"])).mean(0)  # cross-language content length L_v
    z = centred(y)
    # residual per-verse difficulty after a per-language regression on log2 English words
    resid = np.empty_like(z)
    for i in range(z.shape[0]):
        X = np.column_stack([np.ones(len(words)), words])
        beta, *_ = np.linalg.lstsq(X, z[i], rcond=None)
        resid[i] = z[i] - X @ beta
    d = decompose(y)
    r2w = r2(words, col)
    return dict(
        verse_r2_english_words=r2w, verse_r2_xlang_bytes=r2(xbytes, col),
        verse_slope_on_log2_english_words=ols_slope(words, col),
        content_beyond_length_share_of_total=float(d["verse"] * (1 - r2w)),
        length_share_of_total=float(d["verse"] * r2w),
        pairwise_r_centred=pairwise_r(z),
        pairwise_r_after_length=pairwise_r(resid),
    )


def section_d(m: dict, meta: dict, sel: dict) -> dict:
    y = m["logbits"]
    I = interaction(y)
    Ib = interaction(np.log2(m["bytes"]))
    V = len(m["verses"])
    pn = np.tile([meta[v]["proper_noun_density"] for v in m["verses"]], (len(m["langs"]), 1))
    dn = np.tile([meta[v]["divine_name_density"] for v in m["verses"]], (len(m["langs"]), 1))
    out = dict(
        r2_bytes=within_lang_r2(I, [Ib]),
        r2_names=within_lang_r2(I, [pn, dn]),
        r2_bytes_names=within_lang_r2(I, [Ib, pn, dn]),
    )
    if not np.isnan(m["noise"]).any():
        L = len(m["langs"])
        out["noise_share_of_interaction"] = float((L - 1) * (V - 1) / (L * V) * m["noise"].sum() / (I ** 2).sum())
    rms = np.sqrt((I ** 2).mean(1))
    per = {l: float(r) for l, r in zip(m["langs"], rms)}
    out["per_language_rms"] = per
    s = np.linalg.svd(I, compute_uv=False)
    out["svd_share_top3"] = [float(x) for x in (s[:3] ** 2 / (s ** 2).sum())]
    groups: dict[str, dict[str, list[float]]] = {"style": {}, "script": {}}
    for l, r in per.items():
        row = sel.get(l, {})
        groups["style"].setdefault(row.get("translation_style") or "unknown", []).append(r)
        one_byte = float(row.get("bytes_per_char") or 9) < 1.3  # mostly 1-byte UTF-8 (Latin-type) script
        groups["script"].setdefault("<1.3 bytes/char" if one_byte else ">=1.3 bytes/char", []).append(r)
    out["rms_by_group"] = {g: {k: dict(n=len(v), mean=float(np.mean(v))) for k, v in d.items()}
                           for g, d in groups.items()}
    order = sorted(per, key=per.get)
    out["smallest_interaction"] = order[:5]
    out["largest_interaction"] = order[-5:][::-1]
    return out


def summary_line(name: str, m: dict) -> dict:
    d = decompose(m["logbits"])
    tb, tbits = m["bytes"].sum(1), m["bits"].sum(1)
    return dict(arm=name, n_languages=len(m["langs"]), verse=d["verse"], language=d["language"],
                interaction=d["interaction"], elasticity=ols_slope(np.log2(tb), np.log2(tbits)),
                bits_ratio=float(tbits.max() / tbits.min()), bytes_ratio=float(tb.max() / tb.min()),
                pairwise_r_median=pairwise_r(centred(m["logbits"]))["median"])


def section_e(langs: list[str]) -> dict:
    """``langs``: the main-arm languages (the n-gram arms also hold G3 second translations and script controls)."""
    out = {}
    byte = matrix("bible", "byte", min_seeds=1)
    if byte:
        out["neural_byte"] = summary_line("neural byte", byte)
        bpe_same = matrix("bible", "bpe", langs=byte["langs"])
        out["neural_bpe_same_languages"] = summary_line("neural BPE (same languages)", bpe_same)
    for arm, label in (("bible-ngram-char", "char 5-gram"), ("bible-ngram", "byte 5-gram")):
        m = matrix(arm, "byte", langs=langs)
        if m:
            out[arm] = summary_line(label, m)
    return out


# ---------------------------------------------------------------------------------------------- figure
def figure(m: dict, a: dict, b: dict, e: dict, out: Path) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from scdg.analysis.figures import INK, INK_2, NEUTRAL, PALETTE, _label_points, _save, _style

    _style()
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.9), gridspec_kw=dict(width_ratios=[1.15, 1]))
    ax = axes[0]
    tb = m["bytes"].sum(1) / 1e3
    tbits = m["bits"].sum(1) / 8e3  # kilobytes of model code length
    ax.scatter(tb, tbits, s=16, color=PALETTE[0], edgecolor="none", zorder=3)
    lx, ly = np.log2(tb), np.log2(tbits)
    slope = a["elasticity"]
    xs = np.array([tb.min() * 0.9, tb.max() * 1.1])
    ax.plot(xs, 2 ** (ly.mean() + slope * (np.log2(xs) - lx.mean())), color=INK_2, lw=1, zorder=2)
    ax.plot(xs, 2 ** (ly.mean() + (np.log2(xs) - lx.mean())), color=NEUTRAL, lw=0.8, ls="--", zorder=1)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    lab = np.argsort(lx)
    pick = set(lab[:4]) | set(lab[-4:]) | set(np.argsort(ly)[:3]) | set(np.argsort(ly)[-3:])
    _label_points(ax, [(m["langs"][i], tb[i], tbits[i]) for i in sorted(pick)], fontsize=6.5)
    ax.text(0.02, 0.97, f"fitted slope {slope:.2f} "
            f"(90% CI {a['elasticity_ci90'][0]:.2f} to {a['elasticity_ci90'][1]:.2f})\n"
            f"dashed: slope 1 (cost proportional to length)", transform=ax.transAxes, va="top", fontsize=7.5,
            color=INK_2)
    ax.set_xlabel("Test-set size in the language (kB of UTF-8)")
    ax.set_ylabel("Model code length (kB), BPE, seed mean")
    ax.set_title(f"(a) Bytes vary {a['bytes_ratio']:.1f}x across languages, model bits {a['bits_ratio']:.2f}x",
                 loc="left", fontsize=9)

    ax = axes[1]
    rows = [("log2 bytes\n(text length)", b["bytes_split"])]
    rows.append(("neural BPE\nlog2 bits", b))
    if "neural_byte" in e:
        rows.append((f"neural byte\n({e['neural_byte']['n_languages']} langs)", e["neural_byte"]))
    if "bible-ngram-char" in e:
        rows.append(("char 5-gram\nlog2 bits", e["bible-ngram-char"]))
    cols = [("verse", "verse (content)", PALETTE[0]), ("language", "language", PALETTE[1]),
            ("interaction", "language x verse", NEUTRAL)]
    ypos = np.arange(len(rows))[::-1]
    for y_, (name, d) in zip(ypos, rows):
        left = 0.0
        for k, lab_, colr in cols:
            w = d[k]
            ax.barh(y_, w, left=left, color=colr, height=0.6, label=lab_ if y_ == ypos[0] else None)
            if w > 0.06:
                ax.text(left + w / 2, y_, f"{100 * w:.0f}%", ha="center", va="center", fontsize=7.5,
                        color="white" if k != "interaction" else INK)
            left += w
    ax.set_yticks(ypos, [r[0] for r in rows], fontsize=7.5)
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", visible=False)
    ax.set_axisbelow(True)
    ax.set_xlabel("Share of language x verse variance")
    ax.set_title("(b) Bytes depend on the language, bits on the verse", loc="left", fontsize=9)
    ax.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)
    return _save(fig, out, "fig_content_share")


# ---------------------------------------------------------------------------------------------- main
def fmt_ci(ci: list[float]) -> str:
    return f"[{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", type=Path)
    ap.add_argument("--figure", type=Path, help="write fig_content_share.{png,pdf} to this directory")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    rng = np.random.default_rng(args.seed)
    meta, sel = verse_meta(), covariates()

    m = matrix("bible", "bpe", min_seeds=1)
    a, b, c = section_a(m, rng), section_b(m, rng), section_c(m, meta)
    d, e = section_d(m, meta, sel), section_e(m["langs"])
    res = dict(n_languages=len(m["langs"]), n_verses=len(m["verses"]), A=a, B=b, C=c, D=d, E=e)

    print(f"Neural BPE, {len(m['langs'])} languages (script controls excluded), {len(m['verses'])} test verses\n")
    print("A. Bytes vs bits per language")
    print(f"  total bytes vary {a['bytes_ratio']:.2f}x (CV {a['bytes_cv']:.2f}); total bits vary "
          f"{a['bits_ratio']:.2f}x (CV {a['bits_cv']:.2f})")
    print(f"  elasticity of bits on bytes (log-log) {a['elasticity']:.3f}, 90% CI "
          f"[{a['elasticity_ci90'][0]:.3f}, {a['elasticity_ci90'][1]:.3f}], r = {a['r_logbits_logbytes']:.2f}")
    print("\nB. Two-way decomposition of per-verse log2 bits")
    for k in ("verse", "language", "interaction"):
        print(f"  {k:12s} {100 * b[k]:5.1f}%  90% CI {fmt_ci(b['ci90'][k])}   "
              f"(log2 bytes: {100 * b['bytes_split'][k]:5.1f}% {fmt_ci(b['bytes_split']['ci90'][k])})")
    if "interaction_noise_share_of_interaction" in b:
        print(f"  seed noise accounts for {100 * b['interaction_noise_share_of_interaction']:.1f}% of the "
              f"interaction; reliable interaction = {100 * b['interaction_reliable_share_of_total']:.1f}% of total")
    print("\nC. Length vs content")
    print(f"  verse term R^2 on log2 English words {c['verse_r2_english_words']:.3f} "
          f"(slope {c['verse_slope_on_log2_english_words']:.2f}); on cross-language log2 bytes "
          f"{c['verse_r2_xlang_bytes']:.3f}")
    print(f"  => length {100 * c['length_share_of_total']:.1f}% of total, content beyond length "
          f"{100 * c['content_beyond_length_share_of_total']:.1f}%")
    p, q = c["pairwise_r_centred"], c["pairwise_r_after_length"]
    print(f"  pairwise r of language-centred difficulty: median {p['median']:.2f} (min {p['min']:.2f}); "
          f"after removing English length: median {q['median']:.2f} (min {q['min']:.2f}, max {q['max']:.2f})")
    print("\nD. The interaction")
    print(f"  within-language R^2 of interaction on: byte interaction {d['r2_bytes']:.3f}; names "
          f"{d['r2_names']:.3f}; both {d['r2_bytes_names']:.3f}")
    print(f"  SVD shares of top 3 components: {', '.join(f'{100 * s:.1f}%' for s in d['svd_share_top3'])}")
    for g, dd in d["rms_by_group"].items():
        print(f"  RMS interaction by {g}: " + "; ".join(f"{k} {v['mean']:.3f} (n={v['n']})" for k, v in dd.items()))
    print(f"  smallest: {', '.join(d['smallest_interaction'])}; largest: {', '.join(d['largest_interaction'])}")
    print("\nE. Other models (log2 bits per verse)")
    print(f"  {'model':30s} {'L':>3s} {'verse':>6s} {'lang':>6s} {'inter':>6s} {'elast':>6s} {'bits x':>6s} "
          f"{'bytes x':>7s} {'pair r':>6s}")
    for s in [summary_line("neural BPE", m)] + list(e.values()):
        print(f"  {s['arm']:30s} {s['n_languages']:3d} {100 * s['verse']:5.1f}% {100 * s['language']:5.1f}% "
              f"{100 * s['interaction']:5.1f}% {s['elasticity']:6.3f} {s['bits_ratio']:6.2f} {s['bytes_ratio']:7.2f} "
              f"{s['pairwise_r_median']:6.2f}")
    if args.figure:
        for pth in figure(m, a, b, e, args.figure):
            print(f"wrote {pth}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    main()
