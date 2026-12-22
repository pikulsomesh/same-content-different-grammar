"""Per-verse cost of the English Bible counterfactual transforms: where the cost sits and what tracks it.

Reads committed results only (no training, no parser):

- ``results/bible-cf/eng-cf-<variant>/bpe/seed*/verse_bits.tsv`` (final checkpoint, per held-out verse);
- ``results/counterfactual/bible_eng_test_verse_flags.tsv`` from ``scripts/cf_verse_flags.py`` (which test
  verses each transform changed, dependency length before and after, a second-parser flag).

Two parts, kept separate:

1. **Registered secondary** (prereg section 5, H1b and H4: "the effect on test sentences the transform
   changed versus those it left unchanged; unchanged sentences should show about 0, and the changed-sentence
   effect is the dose-adjusted estimate"). Outcome log2 bits per verse, the H4 outcome. Each run is reduced to
   its mean over changed and over unchanged verses; the effect is variant minus identity runs with a Welch
   interval over runs (5 vs 5 seeds). With the same verses on both sides this is the run-level reduction of the
   registered (1|verse) + (1|seed) + (1|variant:seed) model, whose verse term cancels.
2. **Exploratory** (not registered): per-verse cost (mean over seeds, variant minus identity) regressed on the
   change in dependency length per word (the dependency-length-minimization prediction the prereg names for
   H4 prediction 1) and on whether a second parser (Stanza GUM) gives the same output (a per-verse proxy for
   parse noise). Verse-cluster bootstrap intervals.

    python scripts/cf_per_verse_cost.py [--out build/cf_per_verse] [--boot 2000]

Writes ``summary.json``, ``verses.csv`` and a figure; prints markdown tables. See docs/exploratory-cf-per-verse.md.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results" / "bible-cf"
FLAGS = ROOT / "results" / "counterfactual" / "bible_eng_test_verse_flags.tsv"


def load_runs(variant: str) -> pd.DataFrame:
    rows = []
    for d in sorted((RES / f"eng-cf-{variant}" / "bpe").glob("seed*")):
        f = d / "verse_bits.tsv"
        if not f.exists():
            continue
        t = pd.read_csv(f, sep="\t")
        t["seed"] = int(d.name[4:])
        rows.append(t)
    if not rows:
        return pd.DataFrame()
    t = pd.concat(rows, ignore_index=True)
    t["y"] = np.log2(t["bits"])
    t["variant"] = variant
    return t


def welch(a, b, level=0.95):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = a.mean() - b.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = np.sqrt(va + vb)
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    h = stats.t.ppf(0.5 + level / 2, df) * se
    return {"est": d, "lo": d - h, "hi": d + h, "p": float(2 * stats.t.sf(abs(d) / se, df)), "n_var": len(a), "n_id": len(b)}


def run_means(t: pd.DataFrame, changed: set[str]) -> pd.DataFrame:
    t = t.assign(ch=t["verse_id"].isin(changed))
    g = t.groupby(["seed", "ch"])["y"].mean().unstack("ch")
    out = pd.DataFrame({"all": t.groupby("seed")["y"].mean(), "changed": g.get(True), "unchanged": g.get(False)})
    out["contrast"] = out["changed"] - out["unchanged"]
    return out


def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(X, y, rcond=None)[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "cf_per_verse")
    ap.add_argument("--flags", type=Path, default=FLAGS)
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    flags = pd.read_csv(args.flags, sep="\t")
    ident = load_runs("identity")
    variants = sorted(p.name[len("eng-cf-"):] for p in RES.glob("eng-cf-*") if p.name != "eng-cf-identity")
    summary = {"flags": args.flags.name, "registered": {}, "exploratory": {}, "checks": {}}

    # check: the rendered test text from the flags build matches what each run was scored on (bytes per verse)
    for v in ["identity", *variants]:
        t = ident if v == "identity" else load_runs(v)
        if t.empty:
            continue
        b = t.groupby("verse_id")["bytes"].first()
        f = flags[flags["variant"] == v].set_index("verse_id")["bytes"].reindex(b.index)
        mism = int((f != b).sum())
        summary["checks"][v] = {"verses": len(b), "byte_mismatches": mism}
        if mism:
            raise SystemExit(f"{v}: {mism} verses differ in bytes from the scored text; flags are from another build")

    reg_rows, verse_tabs = [], []
    id_mean = ident.groupby("verse_id")["y"].mean()
    for v in variants:
        t = load_runs(v)
        if t.empty:
            continue
        fv = flags[flags["variant"] == v].set_index("verse_id")
        changed = set(fv.index[fv["changed"] == 1])
        rv, ri = run_means(t, changed), run_means(ident, changed)
        cov = len(changed) / len(fv)
        r = {"variant": v, "seeds": len(rv), "coverage": cov, "n_changed": len(changed), "n_unchanged": len(fv) - len(changed)}
        for k in ("all", "changed", "unchanged", "contrast"):
            r[k] = welch(rv[k], ri[k])
        # what the overall effect would be if only changed verses carried it (bits-weighted means differ slightly)
        r["dose_implied_all"] = cov * r["changed"]["est"]
        reg_rows.append(r)

        # per-verse cost and split-half reliability
        vm = t.groupby("verse_id")["y"].mean()
        cost = (vm - id_mean).rename("cost")
        seeds = sorted(set(t["seed"]) & set(ident["seed"]))
        piv_v = t.pivot_table(index="verse_id", columns="seed", values="y")
        piv_i = ident.pivot_table(index="verse_id", columns="seed", values="y")
        ev, od = [s for s in seeds if s % 2 == 0], [s for s in seeds if s % 2 == 1]
        h1 = piv_v[ev].mean(axis=1) - piv_i[ev].mean(axis=1)
        h2 = piv_v[od].mean(axis=1) - piv_i[od].mean(axis=1)
        vt = fv.join(cost).assign(h1=h1, h2=h2, variant=v)
        vt["dl_change_per_word"] = (vt["dl_variant"] - vt["dl_identity"]) / vt["words"]
        vt["log2_words"] = np.log2(vt["words"])
        verse_tabs.append(vt.reset_index())

        ex = {}
        for name, sub in (("changed", vt[vt["changed"] == 1]), ("unchanged", vt[vt["changed"] == 0])):
            ex[name] = {"n": len(sub), "mean_cost": float(sub["cost"].mean()),
                        "share_cheaper": float((sub["cost"] < 0).mean()),
                        "split_half_r": float(sub["h1"].corr(sub["h2"])) if len(sub) > 2 else None}
        ch = vt[vt["changed"] == 1].copy()
        ex["r_cost_dl_change"] = float(ch["cost"].corr(ch["dl_change_per_word"]))
        ex["mean_dl_change_per_word"] = float(ch["dl_change_per_word"].mean())
        ex["r_cost_log2_words"] = float(ch["cost"].corr(ch["log2_words"]))
        if "alt_same" in ch:
            for k, sub in (("parse_stable", ch[ch["alt_same"] == 1]), ("parse_sensitive", ch[ch["alt_same"] == 0])):
                ex[k] = {"n": len(sub), "mean_cost": float(sub["cost"].mean())}
        # cost ~ dl change + parse sensitivity + log2 words, verse bootstrap
        cols = ["dl_change_per_word", "log2_words"] + (["parse_sensitive"] if "alt_same" in ch else [])
        if "alt_same" in ch:
            ch["parse_sensitive"] = 1 - ch["alt_same"]
        X = np.column_stack([np.ones(len(ch))] + [ch[c].to_numpy(float) for c in cols])
        sd = ch[cols].std().to_numpy()
        y = ch["cost"].to_numpy()
        b = ols(X, y)
        bs = np.array([ols(X[i], y[i]) for i in (rng.integers(0, len(y), len(y)) for _ in range(args.boot))])
        ex["regression"] = {c: {"coef": float(b[j + 1]), "lo": float(np.percentile(bs[:, j + 1], 2.5)),
                                "hi": float(np.percentile(bs[:, j + 1], 97.5)), "sd_x": float(sd[j]),
                                "per_sd": float(b[j + 1] * sd[j])} for j, c in enumerate(cols)}
        ex["regression"]["intercept"] = float(b[0])
        ex["regression"]["r2"] = float(1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum())
        rel = ex["changed"]["split_half_r"]
        rel = 2 * rel / (1 + rel)  # Spearman-Brown: reliability of the 5-seed mean
        ex["regression"]["reliability"] = float(rel)
        ex["regression"]["r2_of_reliable"] = float(ex["regression"]["r2"] / rel)
        # predicted cost of a parse-stable changed verse of average length whose dependency length did not change
        x0 = np.array([1.0, 0.0, ch["log2_words"].mean()] + ([0.0] if "alt_same" in ch else []))
        ex["regression"]["cost_at_zero_dl_change"] = float(x0 @ b)
        bx = bs @ x0
        ex["regression"]["cost_at_zero_dl_change_ci"] = [float(np.percentile(bx, 2.5)), float(np.percentile(bx, 97.5))]
        summary["exploratory"][v] = ex

    summary["registered"] = reg_rows
    vt_all = pd.concat(verse_tabs, ignore_index=True)
    vt_all.to_csv(args.out / "verses.csv", index=False)

    # pooled exploratory model over the transforms: cost ~ transform + dl change (+ parse sensitivity), changed verses
    ch = vt_all[vt_all["changed"] == 1].copy()
    vs = sorted(ch["variant"].unique())
    def design(d):
        cols = [np.ones(len(d))] + [(d["variant"] == v).to_numpy(float) for v in vs[1:]]
        cols += [d["dl_change_per_word"].to_numpy(float), d["log2_words"].to_numpy(float)]
        if "alt_same" in d:
            cols.append(1.0 - d["alt_same"].to_numpy(float))
        return np.column_stack(cols)
    X, y = design(ch), ch["cost"].to_numpy()
    b = ols(X, y)
    verses = ch["verse_id"].unique()
    idx = {v: np.flatnonzero(ch["verse_id"].to_numpy() == v) for v in verses}
    bs = []
    for _ in range(args.boot):
        pick = np.concatenate([idx[v] for v in rng.choice(verses, len(verses))])
        bs.append(ols(X[pick], y[pick]))
    bs = np.array(bs)
    k = len(vs)
    names = ["dl_change_per_word", "log2_words"] + (["parse_sensitive"] if "alt_same" in ch else [])
    summary["exploratory"]["pooled"] = {
        "transforms": vs, "n": len(y),
        **{n: {"coef": float(b[k + j]), "lo": float(np.percentile(bs[:, k + j], 2.5)),
               "hi": float(np.percentile(bs[:, k + j], 97.5))} for j, n in enumerate(names)}}

    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, default=float) + "\n")
    figure(vt_all, reg_rows, args.out)
    report(summary)
    return 0


def figure(vt: pd.DataFrame, reg: list[dict], out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vs = [r["variant"] for r in reg]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), gridspec_kw={"width_ratios": [1, 1.25]})
    ax = axes[0]
    for i, r in enumerate(reg):
        for k, (lab, col, dx) in enumerate((("changed", "#c0392b", -0.12), ("unchanged", "#7f8c8d", 0.12))):
            e = r[lab]
            ax.errorbar(i + dx, e["est"], yerr=[[e["est"] - e["lo"]], [e["hi"] - e["est"]]], fmt="o", color=col,
                        ms=4, capsize=2, label=lab if i == 0 else None)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xticks(range(len(vs)), vs, rotation=20, fontsize=8)
    ax.set_ylabel("Δ log2 bits per verse vs identity")
    ax.set_title("Registered split (95% CI over seeds)", fontsize=9)
    ax.legend(fontsize=7, frameon=False)
    ax = axes[1]
    pal = dict(zip(vs, ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#e377c2"]))
    ch = vt[vt["changed"] == 1]
    for v in vs:
        s = ch[ch["variant"] == v]
        ax.scatter(s["dl_change_per_word"], s["cost"], s=5, alpha=0.35, color=pal[v], label=v, linewidths=0)
    ax.axhline(0, color="k", lw=0.6)
    ax.axvline(0, color="k", lw=0.6)
    ax.set_xlabel("Δ dependency length per word (changed verses)")
    ax.set_ylabel("per-verse cost (log2)")
    ax.set_title("Exploratory: cost vs dependency length", fontsize=9)
    ax.legend(fontsize=6, frameon=False, markerscale=2)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(out / f"fig_cf_per_verse.{ext}", dpi=200)


def report(s: dict) -> None:
    f = lambda e: f"{e['est']:+.4f} [{e['lo']:+.4f}, {e['hi']:+.4f}]"
    print("## Registered secondary: changed vs unchanged test verses (log2 bits per verse, variant - identity)\n")
    print("| variant | seeds | changed verses | all | changed | unchanged | changed - unchanged |")
    print("|---|---|---|---|---|---|---|")
    for r in s["registered"]:
        print(f"| {r['variant']} | {r['seeds']} | {r['n_changed']} ({r['coverage']:.0%}) | {f(r['all'])} | "
              f"{f(r['changed'])} | {f(r['unchanged'])} | {f(r['contrast'])} |")
    print("\n## Exploratory: per-verse cost\n")
    print("| variant | split-half r (changed) | split-half r (unchanged) | cheaper (changed) | cheaper (unchanged) | "
          "Δ DL/word | r(cost, Δ DL) | DL coef [95%] | parse-sensitive − stable | R² (of reliable) | cost at Δ DL = 0, parse-stable |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for v, e in s["exploratory"].items():
        if v == "pooled":
            continue
        rg = e["regression"]["dl_change_per_word"]
        ps = (f"{e['parse_sensitive']['mean_cost'] - e['parse_stable']['mean_cost']:+.4f} "
              f"(n={e['parse_sensitive']['n']})") if "parse_sensitive" in e else "n/a"
        print(f"| {v} | {e['changed']['split_half_r']:.2f} | {e['unchanged']['split_half_r'] or float('nan'):.2f} | "
              f"{e['changed']['share_cheaper']:.0%} | {e['unchanged']['share_cheaper']:.0%} | "
              f"{e['mean_dl_change_per_word']:+.2f} | {e['r_cost_dl_change']:+.2f} | "
              f"{rg['coef']:+.4f} [{rg['lo']:+.4f}, {rg['hi']:+.4f}] | {ps} | {e['regression']['r2']:.3f} "
              f"({e['regression']['r2_of_reliable']:.0%}) | {e['regression']['cost_at_zero_dl_change']:+.4f} "
              f"[{e['regression']['cost_at_zero_dl_change_ci'][0]:+.4f}, {e['regression']['cost_at_zero_dl_change_ci'][1]:+.4f}] |")
    p = s["exploratory"]["pooled"]
    print(f"\nPooled (changed verses, transform fixed effects, n = {p['n']}, verse-cluster bootstrap):")
    for k, e in p.items():
        if isinstance(e, dict):
            print(f"- {k}: {e['coef']:+.4f} [{e['lo']:+.4f}, {e['hi']:+.4f}]")


if __name__ == "__main__":
    raise SystemExit(main())
