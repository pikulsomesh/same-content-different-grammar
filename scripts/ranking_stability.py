"""Exploratory: how uncertain is the Bible-arm language ranking, and how stable is it?

Not part of the registered analysis (prereg-v1 registers seed stability G1a and tokenizer agreement G1b only).
Reads committed results only, no training and no corpus build:

    results/bible/<lang>/{bpe,byte}/seed*/{verse_bits.tsv,curve.jsonl,meta.json}
    results/sweep/final-bpe/summary.csv   (dev split = Mark, training books only)

Ranking value throughout is the registered one: mean over the 673 held-out verses of log2 bits per verse, averaged
over seeds (lower = easier, rank 1 = fewest bits). The 50 study languages are ranked; the two script controls
(arb-latn, uig-latn) are left out unless --with-controls.

Sections
A. Rank uncertainty: a two-stage bootstrap that resamples held-out verses (the same draw for every language, since
   the verses are parallel) and, within each language, seeds. Rank intervals, and how many language pairs are
   resolved (the bootstrap interval of their paired difference excludes 0). Verse-only and seed-only bootstraps show
   which source dominates.
B. Content stability: rankings on each test book alone and with each book left out, against the full ranking.
C. Stability over training: ranking at every checkpoint (equal content seen = equal epochs) and at each run's
   dev-best checkpoint, against the final ranking.
D. Equal bytes seen: languages differ in bytes per epoch, so equal content is not equal input. Each language's
   curve is interpolated (linearly in bytes seen) at budgets that are a share of the smallest language's total
   bytes; the ranking at each budget is compared with the final ranking.
E. Recipe multiverse: the 55 seed-0 BPE recipes of the hyperparameter sweep (eng, tur, cmn on Mark). How the
   between-language gaps move across recipes, against seed noise and the SESOI.

    python scripts/ranking_stability.py [--tokenizer bpe] [--n-boot 2000] [--json build/ranking_stability.json]
        [--figure build/ranking_stability.pdf]

See docs/exploratory-ranking-stability.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
CONTROLS = {"arb-latn", "uig-latn"}
SESOI = 0.07


def load_arm(tok: str, with_controls: bool) -> dict:
    """Per-language arrays: final per-verse log2 bits (seeds x verses) and per-checkpoint curves."""
    out = {}
    verse_ids = None
    for d in sorted((RES / "bible").iterdir()):
        lang = d.name
        if lang in CONTROLS and not with_controls:
            continue
        runs = sorted((d / tok).glob("seed*/verse_bits.tsv"))
        if not runs:
            continue
        finals, curves, dev, epochs, tbytes = [], [], [], None, []
        for p in runs:
            with p.open() as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
            ids = [r["verse_id"] for r in rows]
            if verse_ids is None:
                verse_ids = ids
            assert ids == verse_ids, f"{p}: verse order differs"
            finals.append(np.log2([float(r["bits"]) for r in rows]))
            recs = [json.loads(line) for line in (p.parent / "curve.jsonl").open()]
            ep = [r["epoch"] for r in recs]
            if epochs is None:
                epochs = ep
            assert ep == epochs, f"{p}: checkpoint grid differs"
            curves.append([np.mean(np.log2(r["verse_bits"])) for r in recs])
            dev.append([r.get("dev_bits_total", np.nan) for r in recs])
            tbytes.append(json.loads((p.parent / "meta.json").read_text())["train_bytes"])
        out[lang] = dict(final=np.array(finals), curve=np.array(curves), dev=np.array(dev, dtype=float),
                         epochs=np.array(epochs, dtype=float), train_bytes=float(np.mean(tbytes)))
    return {"langs": out, "verse_ids": verse_ids}


def rho(a, b) -> float:
    return float(stats.spearmanr(a, b).statistic)


def section_a(langs: list[str], X: list[np.ndarray], n_boot: int, rng: np.random.Generator) -> dict:
    """X[i]: seeds x verses log2 bits for language i."""
    L, V = len(langs), X[0].shape[1]
    point = np.array([x.mean() for x in X])
    rank = stats.rankdata(point)

    def draw(verses: bool, seeds: bool) -> np.ndarray:
        vals = np.empty((n_boot, L))
        for b in range(n_boot):
            w = np.bincount(rng.integers(0, V, V), minlength=V) / V if verses else np.full(V, 1 / V)
            for i, x in enumerate(X):
                per_seed = x @ w
                s = rng.integers(0, len(per_seed), len(per_seed)) if seeds else np.arange(len(per_seed))
                vals[b, i] = per_seed[s].mean()
        return vals

    res = {}
    for name, (v, s) in {"verse+seed": (True, True), "verse": (True, False), "seed": (False, True)}.items():
        vals = draw(v, s)
        ranks = np.apply_along_axis(stats.rankdata, 1, vals)
        lo90, hi90 = np.quantile(ranks, [0.05, 0.95], axis=0)
        lo95, hi95 = np.quantile(ranks, [0.025, 0.975], axis=0)
        iu = np.triu_indices(L, 1)
        diffs = vals[:, :, None] - vals[:, None, :]
        dlo, dhi = np.quantile(diffs[:, iu[0], iu[1]], [0.025, 0.975], axis=0)
        resolved = (dlo > 0) | (dhi < 0)
        pd_ = point[iu[0]] - point[iu[1]]
        beyond = np.abs(pd_) > SESOI
        res[name] = dict(
            median_ci90_width=float(np.median(hi90 - lo90)), max_ci90_width=float(np.max(hi90 - lo90)),
            median_ci95_width=float(np.median(hi95 - lo95)),
            pairs=int(len(pd_)), pairs_resolved=int(resolved.sum()),
            pairs_beyond_sesoi=int(beyond.sum()), pairs_beyond_sesoi_resolved=int((beyond & resolved).sum()),
            unresolved_max_abs_diff=float(np.abs(pd_[~resolved]).max()) if (~resolved).any() else 0.0,
            per_lang=[dict(lang=l, mean=float(point[i]), rank=float(rank[i]), lo90=float(lo90[i]), hi90=float(hi90[i]),
                           lo95=float(lo95[i]), hi95=float(hi95[i])) for i, l in enumerate(langs)],
        )
    # adjacent pairs in the point ranking: are neighbours distinguishable?
    order = np.argsort(point)
    gaps = np.diff(point[order])
    res["adjacent_gap_median"] = float(np.median(gaps))
    res["range"] = float(point.max() - point.min())
    return res


def section_b(langs: list[str], X: list[np.ndarray], verse_ids: list[str]) -> dict:
    books = [v.split()[0] for v in verse_ids]
    names = list(dict.fromkeys(books))
    full = np.array([x.mean() for x in X])
    out = {}
    for bk in names:
        m = np.array([b == bk for b in books])
        only = np.array([x[:, m].mean() for x in X])
        drop = np.array([x[:, ~m].mean() for x in X])
        out[bk] = dict(n_verses=int(m.sum()), rho_book_only=rho(only, full), rho_leave_out=rho(drop, full),
                       max_rank_shift_leave_out=float(np.max(np.abs(stats.rankdata(drop) - stats.rankdata(full)))))
    return out


def section_c(langs: list[str], A: dict) -> dict:
    epochs = A[langs[0]]["epochs"]
    curves = np.array([A[l]["curve"].mean(0) for l in langs])  # langs x checkpoints (seed mean)
    final = np.array([A[l]["final"].mean() for l in langs])
    # the last checkpoint is the final evaluation
    assert np.allclose(curves[:, -1], final, atol=1e-3), "last checkpoint != verse_bits.tsv"
    per_epoch = []
    for j, e in enumerate(epochs):
        r = stats.rankdata(curves[:, j])
        per_epoch.append(dict(epoch=float(e), frac=float(e / epochs[-1]), rho=rho(curves[:, j], final),
                              max_rank_shift=float(np.max(np.abs(r - stats.rankdata(final))))))
    devbest, best_ep = [], []
    for l in langs:
        vals = []
        for s in range(A[l]["curve"].shape[0]):
            dv = A[l]["dev"][s]
            k = int(np.nanargmin(dv))
            vals.append(A[l]["curve"][s, k])
            best_ep.append(float(epochs[k]))
        devbest.append(np.mean(vals))
    return dict(per_epoch=per_epoch, rho_devbest=rho(devbest, final),
                devbest_epoch_median=float(np.median(best_ep)), devbest_epoch_min=float(np.min(best_ep)),
                max_rank_shift_devbest=float(np.max(np.abs(stats.rankdata(devbest) - stats.rankdata(final)))))


def section_d(langs: list[str], A: dict) -> dict:
    epochs = A[langs[0]]["epochs"]
    final = np.array([A[l]["final"].mean() for l in langs])
    tb = np.array([A[l]["train_bytes"] for l in langs])
    budget_full = tb.min() * epochs[-1]
    out = []
    for share in (0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0):
        B = share * budget_full
        vals = [float(np.interp(B, epochs * A[l]["train_bytes"], A[l]["curve"].mean(0))) for l in langs]
        out.append(dict(share=share, rho_vs_final=rho(vals, final),
                        epochs_seen_min=float(B / tb.max()), epochs_seen_max=float(B / tb.min())))
    return dict(train_bytes_ratio=float(tb.max() / tb.min()), budgets=out)


def section_e(path: Path, bible: dict) -> dict:
    rows = [r for r in csv.DictReader(path.open()) if r["tokenizer"] == "bpe"]
    rows.sort(key=lambda r: float(r["pooled_log2_ratio"]))
    g = lambda r, a, b: math.log2(float(r[f"{a}_final"]) / float(r[f"{b}_final"]))  # noqa: E731
    pairs = [("eng", "cmn"), ("tur", "eng"), ("tur", "cmn")]
    out = {"n_recipes": len(rows), "note": "gap = log2 of the ratio of mean dev bits per verse (Mark), one seed"}
    for k, sub in (("best20", rows[:20]), ("all", rows)):
        d = {}
        for a, b in pairs:
            v = np.array([g(r, a, b) for r in sub])
            d[f"{a}-{b}"] = dict(mean=float(v.mean()), sd=float(v.std(ddof=1)), min=float(v.min()), max=float(v.max()))
        order = [tuple(sorted(("cmn", "eng", "tur"), key=lambda x: float(r[f"{x}_final"]))) for r in sub]
        d["cmn_first_share"] = float(np.mean([o[0] == "cmn" for o in order]))
        d["eng_tur_order_flips"] = int(sum(o[1:] == ("tur", "eng") for o in order))
        out[k] = d
    # seed noise of the same gaps (test split, frozen recipe): SD over seeds of log2(mean bits ratio)
    sd = {}
    for a, b in pairs:
        if a in bible and b in bible:
            fa, fb = bible[a]["final"], bible[b]["final"]
            n = min(len(fa), len(fb))
            v = [math.log2(np.mean(2 ** fa[s]) / np.mean(2 ** fb[s])) for s in range(n)]
            sd[f"{a}-{b}"] = float(np.std(v, ddof=1))
    out["seed_sd_test"] = sd
    return out


def figure(res: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pl = sorted(res["A"]["verse+seed"]["per_lang"], key=lambda d: d["rank"])
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 4.6), gridspec_kw=dict(width_ratios=[1.25, 1]))
    y = np.arange(len(pl))
    ax1.hlines(y, [d["lo95"] for d in pl], [d["hi95"] for d in pl], color="#9aa5b1", lw=1)
    ax1.hlines(y, [d["lo90"] for d in pl], [d["hi90"] for d in pl], color="#3b5b92", lw=2.2)
    ax1.plot([d["rank"] for d in pl], y, "o", ms=2.6, color="black")
    ax1.set_yticks(y, [d["lang"] for d in pl], fontsize=5.5)
    ax1.invert_yaxis()
    ax1.set_xlabel("rank (1 = fewest bits)", fontsize=8)
    ax1.set_title("Rank, 90% and 95% verse+seed bootstrap", fontsize=8)
    ax1.tick_params(axis="x", labelsize=7)
    pe = [d for d in res["C"]["per_epoch"] if d["epoch"] > 0]
    ax2.plot([d["frac"] for d in pe], [d["rho"] for d in pe], "o-", ms=3, color="#3b5b92", label="equal content (epoch)")
    bd = res["D"]["budgets"]
    ax2.plot([d["share"] for d in bd], [d["rho_vs_final"] for d in bd], "s--", ms=3, color="#c0504d",
             label="equal bytes seen")
    ax2.set_xlabel("share of budget (40 epochs; or bytes the smallest corpus sees in 40)", fontsize=7)
    ax2.set_ylabel("Spearman $\\rho$ with final ranking", fontsize=8)
    ax2.set_title("Ranking over training", fontsize=8)
    ax2.legend(fontsize=7, frameon=False, loc="lower right")
    ax2.tick_params(labelsize=7)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    if path.suffix == ".pdf":
        fig.savefig(path.with_suffix(".png"), dpi=200)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tokenizer", default="bpe", choices=["bpe", "byte"])
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--with-controls", action="store_true")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--figure", type=Path)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)

    arm = load_arm(args.tokenizer, args.with_controls)
    A = arm["langs"]
    langs = sorted(A)
    X = [A[l]["final"] for l in langs]
    res = {"tokenizer": args.tokenizer, "n_langs": len(langs), "n_verses": len(arm["verse_ids"]),
           "seeds": {l: int(A[l]["final"].shape[0]) for l in langs}}
    res["A"] = section_a(langs, X, args.n_boot, rng)
    res["B"] = section_b(langs, X, arm["verse_ids"])
    res["C"] = section_c(langs, A)
    res["D"] = section_d(langs, A)
    if args.tokenizer == "bpe":
        res["E"] = section_e(RES / "sweep" / "final-bpe" / "summary.csv", A)

    print(f"# Ranking stability ({args.tokenizer}, {len(langs)} languages, {res['n_verses']} verses)\n")
    print(f"Range of language means: {res['A']['range']:.3f} log2 bits; median adjacent gap "
          f"{res['A']['adjacent_gap_median']:.4f}\n")
    print("## A. Rank uncertainty")
    for k in ("verse+seed", "verse", "seed"):
        a = res["A"][k]
        print(f"- {k:10s}: median 90% rank-CI width {a['median_ci90_width']:.1f} (max {a['max_ci90_width']:.1f}), "
              f"95% {a['median_ci95_width']:.1f}; pairs resolved {a['pairs_resolved']}/{a['pairs']}; "
              f"|diff|>SESOI {a['pairs_beyond_sesoi']} (resolved {a['pairs_beyond_sesoi_resolved']}); "
              f"largest unresolved |diff| {a['unresolved_max_abs_diff']:.3f}")
    print("\n| rank | lang | mean log2 bits | 90% | 95% |\n|---|---|---|---|---|")
    for d in sorted(res["A"]["verse+seed"]["per_lang"], key=lambda d: d["rank"]):
        print(f"| {d['rank']:.0f} | {d['lang']} | {d['mean']:.3f} | {d['lo90']:.0f}-{d['hi90']:.0f} | "
              f"{d['lo95']:.0f}-{d['hi95']:.0f} |")
    print("\n## B. Content: one test book vs all, and leave one book out")
    for bk, d in res["B"].items():
        print(f"- {bk:4s} ({d['n_verses']:3d} verses): book alone rho {d['rho_book_only']:.3f}; "
              f"left out rho {d['rho_leave_out']:.4f}, max rank shift {d['max_rank_shift_leave_out']:.0f}")
    print("\n## C. Over training (equal content = equal epochs)")
    for d in res["C"]["per_epoch"]:
        print(f"- epoch {d['epoch']:4.0f}: rho {d['rho']:.3f}, max rank shift {d['max_rank_shift']:.0f}")
    c = res["C"]
    print(f"- dev-best checkpoint: rho {c['rho_devbest']:.4f}, max rank shift {c['max_rank_shift_devbest']:.0f}, "
          f"best epoch median {c['devbest_epoch_median']:.0f} (min {c['devbest_epoch_min']:.0f})")
    print(f"\n## D. Equal bytes seen (train bytes vary {res['D']['train_bytes_ratio']:.2f}x)")
    for d in res["D"]["budgets"]:
        print(f"- {d['share']:.0%} of the smallest total: rho {d['rho_vs_final']:.3f} "
              f"(epochs seen {d['epochs_seen_min']:.1f}-{d['epochs_seen_max']:.1f})")
    if "E" in res:
        e = res["E"]
        print(f"\n## E. Recipe multiverse ({e['n_recipes']} seed-0 BPE recipes, Mark)")
        for k in ("best20", "all"):
            for p, v in e[k].items():
                if isinstance(v, dict):
                    print(f"- {k:6s} {p}: mean {v['mean']:+.3f}, SD {v['sd']:.3f}, range {v['min']:+.3f}..{v['max']:+.3f}")
            print(f"- {k:6s} cmn easiest in {e[k]['cmn_first_share']:.0%}; eng/tur order flips "
                  f"{e[k]['eng_tur_order_flips']}")
        print(f"- seed SD of the same gaps (test, frozen recipe): " +
              ", ".join(f"{p} {v:.4f}" for p, v in e["seed_sd_test"].items()))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(res, indent=1))
    if args.figure:
        figure(res, args.figure)


if __name__ == "__main__":
    main()
