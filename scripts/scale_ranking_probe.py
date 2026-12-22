"""Exploratory: do the scale-arm language rankings (OpenSubtitles, UN) agree with the Bible arm?

Not registered and not a gate computation (G2 compares UN 5 MB with UN 500 MB only). Reads finished runs on
main and prints a Markdown report; no training, no data files needed, numpy only, runs in about 10 s.

Outcome, as in the other exploratory notes: per language, the mean over held-out items (Bible verses,
subtitle lines, UN rows) of log2 bits per item, after averaging the item's bits over the seeds that exist.
Items are content-identical across languages within an arm, so the means are comparable within an arm. They
are not comparable across arms (different text, item length and recipe), so the arms are compared only
through rankings and through each language's distance from the arm's English.

Uncertainty: a cluster bootstrap over content units (Bible chapters, films, UN documents), drawn
independently in each arm, gives intervals for every language's mean, for each pairwise gap, and for the
Spearman correlation between arms. With 6 languages the exact permutation null of Spearman's rho is very wide
(|rho| >= 0.83 for p < 0.05, two-sided), so the point estimate alone says little.

    python scripts/scale_ranking_probe.py                       # report to stdout
    python scripts/scale_ranking_probe.py --out build/scale_ranking_probe.md --json build/scale_ranking_probe.json
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCALE_ARMS = ["os-5mb", "un-5mb", "os-smax", "un-50mb", "un-500mb"]
# Reference rankings from the Bible arm: the registered BPE model, plus two checks of its robustness.
BIBLE_REFS = [("bible", "bpe"), ("bible", "byte"), ("bible-ngram-char", "char")]
SEEDLESS_TOK = {"bible-ngram-char": "char"}


def cluster_of(arm: str, item_id: str) -> str:
    if arm.startswith("bible"):
        book, _, rest = item_id.partition(" ")
        return f"{book} {rest.split(':')[0]}"
    return item_id.split("#")[0]  # OpenSubtitles '<film>#<row>', UN '<document>#<row>'


def is_lang(name: str) -> bool:
    return "-cf-" not in name and "__" not in name


# Second Bible translations (gate G3): neural BPE runs live in bible-xt, char 5-grams beside the primary ones.
ALT_SOURCES = {"bible/bpe": ("bible-xt", "bpe"), "bible-ngram-char/char": ("bible-ngram-char", "char")}


def load_arm(results: Path, arm: str, tok: str, alts: bool = False) -> dict[str, dict]:
    """lang -> {'ids', 'bits' (items,) seed-mean, 'seeds', 'seed_means' (per-seed mean log2)}.

    With alts=True, load only '<lang>__<translation>' directories instead, keyed by that full name.
    """
    out = {}
    base = results / arm
    if not base.is_dir():
        return out
    for lang_dir in sorted(p for p in base.iterdir() if p.is_dir() and (("__" in p.name) if alts else is_lang(p.name))):
        tok_dir = lang_dir / (tok if tok != "char" else "byte")
        if tok == "char":  # the char 5-gram is stored under its own arm with a single tokenizer dir
            dirs = [d for d in lang_dir.iterdir() if d.is_dir()]
            tok_dir = dirs[0] if dirs else tok_dir
        files = sorted(tok_dir.glob("seed*/verse_bits.tsv"))
        if not files:
            continue
        ids, per_seed = None, []
        for f in files:
            with f.open() as fh:
                rows = list(csv.DictReader(fh, delimiter="\t"))
            these = [r["verse_id"] for r in rows]
            if ids is None:
                ids = these
            elif these != ids:
                raise SystemExit(f"{f}: item order differs from seed {files[0].parent.name}")
            per_seed.append(np.array([float(r["bits"]) for r in rows]))
        bits = np.mean(per_seed, axis=0)
        out[lang_dir.name] = {
            "ids": ids,
            "bits": bits,
            "seeds": [f.parent.name for f in files],
            "seed_means": [float(np.mean(np.log2(b))) for b in per_seed],
        }
    return out


def rankdata(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x, kind="stable")
    r = np.empty(len(x))
    r[order] = np.arange(1, len(x) + 1)
    for v in np.unique(x):  # average ties
        m = x == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = rankdata(np.asarray(a)), rankdata(np.asarray(b))
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def kendall(a, b) -> float:
    s = 0
    pairs = list(itertools.combinations(range(len(a)), 2))
    for i, j in pairs:
        s += np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
    return float(s / len(pairs))


def exact_perm_p(rho: float, n: int) -> float:
    """Two-sided exact permutation p-value of Spearman's rho for n untied ranks."""
    base = np.arange(1, n + 1, dtype=float)
    if n > 8:
        return float("nan")
    vals = np.array([np.corrcoef(base, p)[0, 1] for p in itertools.permutations(base)])
    return float(np.mean(np.abs(vals) >= abs(rho) - 1e-12))


def cluster_index(arm: str, ids: list[str]) -> list[np.ndarray]:
    groups: dict[str, list[int]] = {}
    for i, x in enumerate(ids):
        groups.setdefault(cluster_of(arm, x), []).append(i)
    return [np.array(v) for v in groups.values()]


def boot_means(arm: str, data: dict[str, dict], langs: list[str], reps: int, rng) -> np.ndarray:
    """(reps, L) cluster-bootstrap means of log2 bits, same clusters for every language (paired)."""
    ids = data[langs[0]]["ids"]
    for lang in langs:
        if data[lang]["ids"] != ids:
            raise SystemExit(f"{arm}/{lang}: held-out items differ from {langs[0]}")
    clusters = cluster_index(arm, ids)
    logb = np.stack([np.log2(data[lang]["bits"]) for lang in langs])  # (L, V)
    csum = np.stack([logb[:, c].sum(axis=1) for c in clusters], axis=1)  # (L, K)
    csize = np.array([len(c) for c in clusters], dtype=float)
    k = len(clusters)
    out = np.empty((reps, len(langs)))
    for r in range(reps):
        draw = np.bincount(rng.integers(0, k, k), minlength=k)
        out[r] = csum @ draw / (csize @ draw)
    return out


def fmt(x, nd=3):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def mean_log2(d: dict) -> float:
    return float(np.mean(np.log2(d["bits"])))


def mean_bits(d: dict) -> float:
    return float(np.mean(d["bits"]))


def translation_swaps(langs, ref, alt, scale):
    """Spearman rho for every way of replacing reference languages by their second translation."""
    options = {l: [None] + sorted(k for k in alt if k.split("__")[0] == l) for l in langs}
    m_sc = np.array([mean_log2(scale[l]) for l in langs])
    rows = []
    for combo in itertools.product(*(options[l] for l in langs)):
        if all(c is None for c in combo) or len(rows) > 256:
            continue
        m = np.array([mean_log2(alt[c]) if c else mean_log2(ref[l]) for l, c in zip(langs, combo)])
        rows.append(dict(swapped=[c for c in combo if c], spearman=spearman(m, m_sc),
                         rank=dict(zip(langs, rankdata(m).tolist()))))
    return rows


def compare(ref_name, ref, scale_name, scale, reps, rng, alt=None):
    langs = sorted(set(ref) & set(scale))
    res = {"ref": ref_name, "scale": scale_name, "langs": langs}
    if len(langs) < 3:
        res["note"] = f"only {len(langs)} shared language(s); no ranking comparison"
        return res
    ref_arm, scale_arm = ref_name.split("/")[0], scale_name.split("/")[0]
    m_ref = np.array([np.mean(np.log2(ref[l]["bits"])) for l in langs])
    m_sc = np.array([np.mean(np.log2(scale[l]["bits"])) for l in langs])
    b_ref = boot_means(ref_arm, ref, langs, reps, rng)
    b_sc = boot_means(scale_arm, scale, langs, reps, rng)
    rho = spearman(m_ref, m_sc)
    boot_rho = np.array([spearman(b_ref[i], b_sc[i]) for i in range(reps)])
    res.update(
        mean_ref=dict(zip(langs, m_ref.tolist())),
        mean_scale=dict(zip(langs, m_sc.tolist())),
        ci_ref={l: np.percentile(b_ref[:, i], [2.5, 97.5]).tolist() for i, l in enumerate(langs)},
        ci_scale={l: np.percentile(b_sc[:, i], [2.5, 97.5]).tolist() for i, l in enumerate(langs)},
        rank_ref=dict(zip(langs, rankdata(m_ref).tolist())),
        rank_scale=dict(zip(langs, rankdata(m_sc).tolist())),
        spearman=rho,
        kendall=kendall(m_ref, m_sc),
        perm_p=exact_perm_p(rho, len(langs)),
        boot_rho_ci=np.nanpercentile(boot_rho, [2.5, 97.5]).tolist(),
        boot_rho_pos=float(np.nanmean(boot_rho > 0)),
        loo={l: spearman(np.delete(m_ref, i), np.delete(m_sc, i)) for i, l in enumerate(langs)},
        range_ref=float(m_ref.max() - m_ref.min()),
        range_scale=float(m_sc.max() - m_sc.min()),
    )
    # Metric check: mean bits per item (no log) weights long items more.
    mb_ref = np.array([mean_bits(ref[l]) for l in langs])
    mb_sc = np.array([mean_bits(scale[l]) for l in langs])
    res["spearman_mean_bits"] = spearman(mb_ref, mb_sc)
    res["rank_ref_mean_bits"] = dict(zip(langs, rankdata(mb_ref).tolist()))
    res["rank_scale_mean_bits"] = dict(zip(langs, rankdata(mb_sc).tolist()))
    if alt:
        res["swaps"] = translation_swaps(langs, ref, alt, scale)
    pairs = []
    for i, j in itertools.combinations(range(len(langs)), 2):
        d_ref, d_sc = m_ref[i] - m_ref[j], m_sc[i] - m_sc[j]
        ci_r = np.percentile(b_ref[:, i] - b_ref[:, j], [2.5, 97.5])
        ci_s = np.percentile(b_sc[:, i] - b_sc[:, j], [2.5, 97.5])
        res_r, res_s = ci_r[0] > 0 or ci_r[1] < 0, ci_s[0] > 0 or ci_s[1] < 0
        if res_r and res_s:
            verdict = "agree" if np.sign(d_ref) == np.sign(d_sc) else "reversed"
        else:
            verdict = "unresolved"
        pairs.append(dict(a=langs[i], b=langs[j], d_ref=float(d_ref), d_scale=float(d_sc),
                          ci_ref=ci_r.tolist(), ci_scale=ci_s.tolist(), verdict=verdict))
    res["pairs"] = pairs
    res["pair_counts"] = {v: sum(p["verdict"] == v for p in pairs) for v in ("agree", "reversed", "unresolved")}
    if "eng" in langs:
        e = langs.index("eng")
        res["vs_eng_ref"] = dict(zip(langs, (m_ref - m_ref[e]).tolist()))
        res["vs_eng_scale"] = dict(zip(langs, (m_sc - m_sc[e]).tolist()))
    return res


def report(arms: dict, comps: list[dict], reps: int) -> str:
    L = ["# Scale-arm vs Bible-arm language rankings (exploratory, partial)", ""]
    L += ["Generated by `python scripts/scale_ranking_probe.py`. Outcome: mean log2 bits per held-out item "
          "(seed-averaged), lower = easier. Intervals: 95% cluster bootstrap "
          f"({reps} draws; Bible chapters, films, UN documents).", ""]
    L += ["## Runs found", "", "| Arm | Tokenizer | Languages (seeds) |", "| --- | --- | --- |"]
    for (arm, tok), data in arms.items():
        if data:
            L.append(f"| {arm} | {tok} | " + ", ".join(f"{l} ({len(d['seeds'])})" for l, d in data.items()) + " |")
    L.append("")
    for c in comps:
        L += [f"## {c['scale']} vs {c['ref']}", ""]
        if "note" in c:
            L += [c["note"] + ".", ""]
            continue
        L += ["| Language | Ref mean [95% CI] | Ref rank | Scale mean [95% CI] | Scale rank | Ref − eng | Scale − eng |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
        for l in sorted(c["langs"], key=lambda x: c["mean_ref"][x]):
            cr, cs = c["ci_ref"][l], c["ci_scale"][l]
            ve = (fmt(c["vs_eng_ref"][l]), fmt(c["vs_eng_scale"][l])) if "vs_eng_ref" in c else ("", "")
            L.append(f"| {l} | {fmt(c['mean_ref'][l])} [{fmt(cr[0])}, {fmt(cr[1])}] | {c['rank_ref'][l]:.0f} "
                     f"| {fmt(c['mean_scale'][l])} [{fmt(cs[0])}, {fmt(cs[1])}] | {c['rank_scale'][l]:.0f} | {ve[0]} | {ve[1]} |")
        lo, hi = c["boot_rho_ci"]
        L += ["", f"- Spearman rho = **{fmt(c['spearman'], 2)}** (Kendall tau {fmt(c['kendall'], 2)}; exact "
              f"permutation p = {fmt(c['perm_p'], 2)}; bootstrap 95% interval [{fmt(lo, 2)}, {fmt(hi, 2)}], "
              f"share of draws with rho > 0: {fmt(c['boot_rho_pos'], 2)}).",
              "- Leave one language out: " + ", ".join(f"without {l} {fmt(v, 2)}" for l, v in c["loo"].items()) + ".",
              f"- Same comparison on mean bits per item instead of mean log2 bits: rho = {fmt(c['spearman_mean_bits'], 2)} "
              f"(ref order {' < '.join(sorted(c['langs'], key=c['rank_ref_mean_bits'].get))}; scale order "
              f"{' < '.join(sorted(c['langs'], key=c['rank_scale_mean_bits'].get))}).",
              f"- Spread of language means (max − min): ref {fmt(c['range_ref'])}, scale {fmt(c['range_scale'])} log2.",
              f"- Language pairs ({len(c['pairs'])}): " + ", ".join(f"{k} {v}" for k, v in c["pair_counts"].items())
              + " (resolved = both bootstrap intervals exclude 0).", ""]
        for sw in c.get("swaps", []):
            L.append(f"- Second translation for {', '.join(sw['swapped'])}: rho = {fmt(sw['spearman'], 2)} (ref order "
                     f"{' < '.join(sorted(c['langs'], key=sw['rank'].get))}).")
        if c.get("swaps"):
            L.append("")
        rev = [p for p in c["pairs"] if p["verdict"] == "reversed"]
        if rev:
            L.append("Reversed pairs (a − b, ref vs scale): " + "; ".join(
                f"{p['a']}−{p['b']} {p['d_ref']:+.3f} vs {p['d_scale']:+.3f}" for p in rev) + ".")
            L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", type=Path, default=ROOT / "results")
    ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261222)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    rng = np.random.default_rng(a.seed)
    arms = {}
    alts = {}
    for arm, tok in BIBLE_REFS:
        arms[(arm, tok)] = load_arm(a.results, arm, tok)
        src = ALT_SOURCES.get(f"{arm}/{tok}")
        if src:
            alts[f"{arm}/{tok}"] = load_arm(a.results, src[0], src[1], alts=True)
    for arm in SCALE_ARMS:
        arms[(arm, "bpe")] = load_arm(a.results, arm, "bpe")
    comps = []
    scale_present = [arm for arm in SCALE_ARMS if arms[(arm, "bpe")]]
    for arm in scale_present:
        for ref_arm, tok in BIBLE_REFS:
            if arms[(ref_arm, tok)]:
                comps.append(compare(f"{ref_arm}/{tok}", arms[(ref_arm, tok)], f"{arm}/bpe", arms[(arm, "bpe")],
                                     a.reps, rng, alt=alts.get(f"{ref_arm}/{tok}")))
    # Scale arms against each other (e.g. OpenSubtitles vs UN on the shared six), when both have runs.
    for x, y in itertools.combinations(scale_present, 2):
        comps.append(compare(f"{x}/bpe", arms[(x, "bpe")], f"{y}/bpe", arms[(y, "bpe")], a.reps, rng))
    text = report(arms, comps, a.reps)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text + "\n")
    else:
        print(text)
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(comps, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
