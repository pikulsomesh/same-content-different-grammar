"""Exploratory probe: the verse-level fingerprint of a model's cost belongs to the translation, not the language.

Not part of the registered analysis, and not a gate computation (G3 is computed by the registered pipeline).
Reads only committed per-verse scores and data/bible/{selection,extra_translations}.csv. No corpus build, no
training, CPU only (a few seconds). Loading and the interaction helper come from scripts/content_share_probe.py.

Definitions (outcome y[t, v] = log2 bits of held-out verse v for text t, final checkpoint, mean over seeds of the
per-seed log2 bits; 673 test verses common to every text):

* content reference c[v]: mean over the 50 main Bible languages of y[l, v], leaving out the base language(s) of
  the texts being compared, so a text is never compared against a reference that contains itself.
* fingerprint f[t, v] = y[t, v] - mean_v y[t, .] - (c[v] - mean_v c): what is left of a text's per-verse cost
  once its own level and the shared content are removed (the language x verse interaction, for one text).
* fingerprint correlation r(a, b) = Pearson correlation of f[a, .] and f[b, .] over verses.

Comparisons:
1. Same text, other script: uig vs uig-latn, arb vs arb-latn (lossless transliteration; same translation).
2. Same language, other translation: the G3 second translations (results/bible-xt/<lang>__<tid>) vs the main
   translation of that language.
3. Other languages: every pair of the 50 main languages.

Also reported:
* noise ceiling: reliability of each text's seed-mean fingerprint, from the mean correlation between single-seed
  fingerprints stepped up with Spearman-Brown to the number of seeds; the ceiling for r(a, b) is
  sqrt(rel_a * rel_b), and r / ceiling is the disattenuated correlation.
* verse-bootstrap 90% CIs of every reported correlation (1,000 resamples).
* rank of the other translation: how many main languages have a fingerprint closer (higher r) to the main
  translation than the same language's second translation has.
* the same comparisons on the char 5-gram baseline (results/bible-ngram-char, all 8 G3 translations, one fit
  each) and on log2 UTF-8 bytes (a property of the text alone, no model), to show the fingerprint is in the text.
* the first SVD component of the 50-language interaction matrix vs translation style (formal/literal = 1,
  meaning-based = 0; data/bible/selection.csv).

    python scripts/translation_fingerprint_probe.py [--json build/translation_fingerprint.json] [--figure DIR]

See docs/exploratory-translation-fingerprint.md.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("content_share_probe", ROOT / "scripts" / "content_share_probe.py")
csp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(csp)

RES = csp.RES
META = ROOT / "data" / "bible"
SCRIPT_PAIRS = [("uig", "uig-latn"), ("arb", "arb-latn")]
N_BOOT = 1000


# ---------------------------------------------------------------------------------------------- loading
def main_langs() -> list[str]:
    with (META / "selection.csv").open() as f:
        return sorted(r["lang"] for r in csv.DictReader(f))


def styles() -> dict[str, str]:
    with (META / "selection.csv").open() as f:
        return {r["lang"]: r["style"] for r in csv.DictReader(f)}


def extra_translations() -> list[dict[str, str]]:
    with (META / "extra_translations.csv").open() as f:
        return list(csv.DictReader(f))


def seed_logbits(arm: str, text: str, tok: str, verses: list[str]) -> np.ndarray | None:
    """[seeds, V] per-seed log2 bits on the given verses, or None if the text has no runs."""
    runs = csp.load_runs(arm, text, tok)
    if not runs:
        return None
    return np.log2(np.array([[r[v][0] for v in verses] for r in runs]))


def load_arm(arm: str, xt_arm: str, tok: str, main: list[str], extras: list[str]) -> dict | None:
    """Per-seed log2 bits (and log2 bytes) for the main languages plus extra texts on their common verses."""
    raw: dict[str, list[dict]] = {}
    for t in main:
        runs = csp.load_runs(arm, t, tok)
        if runs:
            raw[t] = runs
    for t in extras:
        runs = csp.load_runs(xt_arm if "__" in t else arm, t, tok)
        if runs:
            raw[t] = runs
    if not raw:
        return None
    verses = sorted(set.intersection(*(set(r) for runs in raw.values() for r in runs)))
    seeds = {t: np.log2(np.array([[r[v][0] for v in verses] for r in runs])) for t, runs in raw.items()}
    logbytes = {t: np.log2(np.array([runs[0][v][1] for v in verses], dtype=float)) for t, runs in raw.items()}
    return dict(verses=verses, seeds=seeds, logbytes=logbytes,
                main=[t for t in main if t in raw], extras=[t for t in extras if t in raw])


# ---------------------------------------------------------------------------------------------- core
def base(text: str) -> str:
    return text.split("__")[0].removesuffix("-latn")


def reference(y: dict[str, np.ndarray], main: list[str], exclude: set[str]) -> np.ndarray:
    return np.mean([y[l] for l in main if l not in exclude], axis=0)


def fingerprint(x: np.ndarray, ref: np.ndarray) -> np.ndarray:
    """x, ref: [..., V]. Remove the text's own mean and the centred content reference."""
    return x - x.mean(-1, keepdims=True) - (ref - ref.mean())


def corr(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(a, b)[0, 1])


def boot_corr(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> list[float]:
    V = len(a)
    idx = rng.integers(0, V, (N_BOOT, V))
    A, B = a[idx], b[idx]
    A = A - A.mean(1, keepdims=True)
    B = B - B.mean(1, keepdims=True)
    r = (A * B).sum(1) / np.sqrt((A * A).sum(1) * (B * B).sum(1))
    return [float(np.quantile(r, 0.05)), float(np.quantile(r, 0.95))]


def reliability(seed_fp: np.ndarray) -> float:
    """Spearman-Brown reliability of the seed-mean fingerprint from single-seed fingerprints [S, V]."""
    S = seed_fp.shape[0]
    if S < 2:
        return float("nan")
    c = np.corrcoef(seed_fp)
    r1 = float(c[~np.eye(S, dtype=bool)].mean())
    return S * r1 / (1 + (S - 1) * r1)


def compare(data: dict, a: str, b: str, rng: np.random.Generator, measure: str = "bits") -> dict:
    """Fingerprint correlation between texts a and b, with CI, noise ceiling and rank among main languages."""
    main = data["main"]
    y = {t: s.mean(0) for t, s in data["seeds"].items()} if measure == "bits" else data["logbytes"]
    ref = reference(y, main, {base(a), base(b)})
    fa, fb = fingerprint(y[a], ref), fingerprint(y[b], ref)
    out = dict(a=a, b=b, r=corr(fa, fb), ci90=boot_corr(fa, fb, rng))
    if measure == "bits":
        ra = reliability(fingerprint(data["seeds"][a], ref))
        rb = reliability(fingerprint(data["seeds"][b], ref))
        out.update(rel_a=ra, rel_b=rb, n_seeds_a=len(data["seeds"][a]), n_seeds_b=len(data["seeds"][b]))
        if np.isfinite(ra) and np.isfinite(rb):
            out["ceiling"] = float(np.sqrt(ra * rb))
            out["r_disattenuated"] = out["r"] / out["ceiling"]
    # how many other main languages are closer to a than b is (a is the main-translation side)
    others = []
    for l in main:
        if base(l) in {base(a), base(b)}:
            continue
        ref_l = reference(y, main, {base(a), l})
        others.append((corr(fingerprint(y[a], ref_l), fingerprint(y[l], ref_l)), l))
    others.sort(reverse=True)
    out["n_main_closer"] = sum(r > out["r"] for r, _ in others)
    out["nearest_main"] = [[l, round(r, 3)] for r, l in others[:3]]
    return out


def other_language_pairs(data: dict, measure: str = "bits") -> np.ndarray:
    """Fingerprint correlations for all pairs of main languages (leave-pair-out reference)."""
    main = data["main"]
    y = {t: s.mean(0) for t, s in data["seeds"].items()} if measure == "bits" else data["logbytes"]
    M = np.array([y[l] for l in main])
    tot, L = M.sum(0), len(main)
    rs = []
    for i in range(L):
        for j in range(i + 1, L):
            ref = (tot - M[i] - M[j]) / (L - 2)
            rs.append(corr(fingerprint(M[i], ref), fingerprint(M[j], ref)))
    return np.array(rs)


def summarize(rs: np.ndarray) -> dict:
    q = np.quantile(rs, [0.05, 0.5, 0.95])
    return dict(n=int(len(rs)), median=float(q[1]), q05=float(q[0]), q95=float(q[2]), max=float(rs.max()))


def svd_style(data: dict, sty: dict[str, str]) -> dict:
    main = data["main"]
    y = np.array([data["seeds"][l].mean(0) for l in main])
    inter = csp.interaction(y)
    U, s, _ = np.linalg.svd(inter, full_matrices=False)
    score = U[:, 0] * s[0]
    formal = np.array([1.0 if sty.get(l) in {"formal", "literal"} else 0.0 for l in main])
    r = corr(score, formal)
    sign = -1.0 if r < 0 else 1.0  # orient so that formal translations score high
    order = np.argsort(-sign * score)
    return dict(share_of_interaction=float(s[0] ** 2 / (s ** 2).sum()), r_formal=abs(r),
                formal_end=[main[i] for i in order[:6]], meaning_end=[main[i] for i in order[-6:][::-1]],
                n_formal=int(formal.sum()), n_meaning=int(len(main) - formal.sum()))


# ---------------------------------------------------------------------------------------------- run
def run_arm(arm: str, xt_arm: str, tok: str, rng: np.random.Generator, with_scripts: bool) -> dict | None:
    main = main_langs()
    xts = extra_translations()
    extras = [x["lang"] for x in xts] + ([b for _, b in SCRIPT_PAIRS] if with_scripts else [])
    data = load_arm(arm, xt_arm, tok, main, extras)
    if data is None:
        return None
    out = dict(arm=arm, tokenizer=tok, n_verses=len(data["verses"]), n_main=len(data["main"]))
    out["script"] = [compare(data, a, b, rng) for a, b in SCRIPT_PAIRS if with_scripts and b in data["extras"]]
    out["translation"] = [compare(data, x["base_lang"], x["lang"], rng) for x in xts if x["lang"] in data["extras"]]
    out["translation_bytes"] = [compare(data, x["base_lang"], x["lang"], rng, "bytes")
                                for x in xts if x["lang"] in data["extras"]]
    out["other_languages"] = summarize(other_language_pairs(data))
    out["other_languages_bytes"] = summarize(other_language_pairs(data, "bytes"))
    rels = [reliability(fingerprint(data["seeds"][l], reference(
        {t: s.mean(0) for t, s in data["seeds"].items()}, data["main"], {l}))) for l in data["main"]]
    rels = [r for r in rels if np.isfinite(r)]
    if rels:
        out["main_reliability"] = dict(median=float(np.median(rels)), min=float(np.min(rels)))
    out["svd"] = svd_style(data, styles())
    out["_other_rs"] = other_language_pairs(data).tolist()
    return out


def figure(res: dict, out_dir: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from scdg.analysis.figures import INK, INK_2, NEUTRAL, PALETTE, _save, _style

    _style()
    fig, ax = plt.subplots(figsize=(5.2, 2.7))
    rows = [("Same translation,\nother script", res["script"], PALETTE[0]),
            ("Same language,\nother translation", res["translation"], PALETTE[1])]
    other = np.array(res["_other_rs"])
    jitter = np.random.default_rng(0).uniform(-0.18, 0.18, len(other))
    ax.scatter(other, 2 + jitter, s=5, color=NEUTRAL, alpha=0.5, lw=0, zorder=1)
    for y, (label, items, color) in enumerate(rows):
        offs = np.linspace(-0.3, 0.3, len(items)) if len(items) > 1 else [0.0]
        for it, dy in zip(sorted(items, key=lambda d: d["r"]), offs):
            yy = y + dy
            ax.plot(it["ci90"], [yy, yy], color=color, lw=1.2, alpha=0.6, zorder=2)
            ax.scatter([it["r"]], [yy], s=18, color=color, zorder=3)
            name = it["b"].split("__")[0] if "__" in it["b"] else it["a"]
            left = y == 0  # script pairs sit next to the ceiling line: label on the left
            ax.annotate(name, (it["ci90"][0] if left else it["ci90"][1], yy), xytext=(-4 if left else 4, 0),
                        textcoords="offset points", ha="right" if left else "left", va="center", fontsize=6.5,
                        color=INK_2)
    ceilings = [it["ceiling"] for it in res["script"] + res["translation"] if "ceiling" in it]
    if ceilings:
        ax.axvline(float(np.median(ceilings)), color=INK_2, lw=0.8, ls=":", zorder=0)
        ax.text(float(np.median(ceilings)) - 0.01, 2.4, "seed-noise\nceiling", fontsize=6.5, color=INK_2, ha="right",
                va="center")
    ax.axvline(0, color=INK, lw=0.5, zorder=0)
    ax.set_yticks([0, 1, 2], [rows[0][0], rows[1][0], "Other language\n(all pairs)"])
    ax.set_ylim(2.6, -0.55)
    ax.set_xlim(-0.35, 1.02)
    ax.set_xlabel("Verse-level fingerprint correlation (r)")
    fig.tight_layout()
    return _save(fig, out_dir, "fig_translation_fingerprint")


def fmt(it: dict) -> str:
    s = f"{it['a']} vs {it['b']}: r = {it['r']:+.2f} [{it['ci90'][0]:+.2f}, {it['ci90'][1]:+.2f}]"
    if "ceiling" in it:
        s += f", ceiling {it['ceiling']:.2f}, disattenuated {it['r_disattenuated']:+.2f}"
    s += f"; {it['n_main_closer']} main languages closer (nearest: {', '.join(f'{l} {r:+.2f}' for l, r in it['nearest_main'])})"
    return s


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", type=Path, default=ROOT / "build" / "translation_fingerprint.json")
    ap.add_argument("--figure", type=Path, default=None, help="directory for the figure (PDF + PNG)")
    args = ap.parse_args(argv)
    rng = np.random.default_rng(0)
    res = {}
    for key, arm, xt_arm, tok, scripts in [("bpe", "bible", "bible-xt", "bpe", True),
                                            ("char5", "bible-ngram-char", "bible-ngram-char", "byte", True)]:
        r = run_arm(arm, xt_arm, tok, rng, scripts)
        if r is None:
            continue
        res[key] = r
        print(f"\n== {arm}/{tok}: {r['n_main']} main languages, {r['n_verses']} verses")
        if "main_reliability" in r:
            print(f"  fingerprint reliability (seed-mean, main langs): median {r['main_reliability']['median']:.2f}, "
                  f"min {r['main_reliability']['min']:.2f}")
        print("  same translation, other script:")
        for it in r["script"]:
            print("    " + fmt(it))
        print("  same language, other translation:")
        for it in r["translation"]:
            print("    " + fmt(it))
        o = r["other_languages"]
        print(f"  other-language pairs (n={o['n']}): median {o['median']:+.2f}, 90% range "
              f"[{o['q05']:+.2f}, {o['q95']:+.2f}], max {o['max']:+.2f}")
        print("  log2 bytes (text only): same language, other translation: "
              + ", ".join(f"{it['a']} {it['r']:+.2f}" for it in r["translation_bytes"])
              + f"; other-language median {r['other_languages_bytes']['median']:+.2f}")
        s = r["svd"]
        print(f"  SVD 1st component: {100 * s['share_of_interaction']:.1f}% of interaction, |r| with formal style "
              f"{s['r_formal']:.2f}; formal end {s['formal_end']}, meaning end {s['meaning_end']}")
    if args.figure and "bpe" in res:
        for p in figure(res["bpe"], args.figure):
            print(f"wrote {p}")
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps({k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")}
                                     for k, v in res.items()}, indent=1))
    print(f"wrote {args.json}")
    return res


if __name__ == "__main__":
    main()
