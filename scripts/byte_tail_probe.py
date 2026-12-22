"""Exploratory probe (not registered): are byte-level rankings settled at the final checkpoint?

Byte runs are still improving at the end of training (run_qc: 0.5-0.9 % in the last 5 %), while BPE runs have
flattened. The registered outcome is the final checkpoint (prereg section 4) and is not changed by this probe; it
asks how much the H2 data (Bible arm, tokenizer B) and G1b (BPE vs byte ranking) could move if training went on.

For every Bible-arm language that has finished runs under both tokenizers it reports
  1. tail improvement per run: relative drop in mean log2 bits per verse over the last 5 % and 10 % of steps,
     and where the dev-best checkpoint is;
  2. ranking settling: Spearman rho of the seed-averaged ranking at each checkpoint vs the final ranking,
     per tokenizer (when did the order stop changing?);
  3. a bounded continuation: every byte run continues at its own last-interval rate for k more intervals
     (k = 1, 2, 4, i.e. 5-20 % more training at the final rate, an upper bound under a cosine schedule that
     has already reached its floor); rank shifts, G1b and the agglutinative-fusional gap under each k;
  4. whether the tail improvement tracks morphology, bytes per verse or byte premium (if it does, under-training
     could bias H2; if not, it is a common shift that leaves rankings alone).

Usage: python scripts/byte_tail_probe.py [--results results] [--out build/byte_tail_probe.md]
Needs only results/bible/*/{bpe,byte}/seed*/curve.jsonl and typology/data/features_coded.csv. Runs in seconds.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ARM = "bible"
TOKS = ("bpe", "byte")
NOT_CONFIRMATORY = {"epo"}  # Esperanto: RQ4 only, out of H1-H3 (prereg PR 20)
CONTINUE_K = (0, 1, 2, 4)


def load_curves(results: Path, selection: set[str]) -> pd.DataFrame:
    """One row per run and checkpoint: mean log2 bits per test verse and dev bits per verse."""
    rows = []
    for curve_p in sorted((results / ARM).glob("*/*/seed*/curve.jsonl")):
        seed_dir = curve_p.parent
        tok, lang = seed_dir.parent.name, seed_dir.parent.parent.name
        if tok not in TOKS or lang not in selection or not (seed_dir / "verse_bits.tsv").exists():
            continue
        meta = json.loads((seed_dir / "meta.json").read_text())
        recs = [json.loads(l) for l in curve_p.read_text().splitlines() if l.strip()]
        if recs[-1]["step"] != meta["total_steps"]:
            continue  # unfinished (the pipeline refuses these too)
        for r in recs:
            vb = np.asarray(r["verse_bits"], dtype=float)
            rows.append(dict(lang=lang, tok=tok, seed=int(seed_dir.name[4:]), step=r["step"],
                             frac=r["step"] / meta["total_steps"], y=float(np.mean(np.log2(vb))),
                             dev=r.get("dev_bits_per_verse"), test_bytes=meta["test_bytes"]))
    return pd.DataFrame(rows)


def rho(a: pd.Series, b: pd.Series) -> float:
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    return float(stats.spearmanr(j.iloc[:, 0], j.iloc[:, 1]).statistic) if len(j) >= 3 else float("nan")


def md(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(floatfmt.format(v) if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default="results")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", default="build/byte_tail_probe.md")
    ap.add_argument("--json", default="build/byte_tail_probe.json")
    a = ap.parse_args()
    repo = Path(a.repo)
    sel = set(pd.read_csv(repo / "data/bible/selection.csv", dtype=str)["lang"])
    feats = pd.read_csv(repo / "typology/data/features_coded.csv").set_index("lang")
    c = load_curves(Path(a.results), sel)
    if c.empty:
        raise SystemExit("no finished Bible runs")
    both = sorted(set(c[c.tok == "byte"].lang) & set(c[c.tok == "bpe"].lang))
    c = c[c.lang.isin(both)]
    out: dict = dict(langs=both, n_langs=len(both))
    lines = [f"# Byte-level tail probe (exploratory, not registered)\n",
             f"Bible arm, {len(both)} languages with finished runs under both tokenizers: {', '.join(both)}. "
             "Outcome: mean log2 bits per test verse (the ranking value). The registered analysis uses the final "
             "checkpoint; nothing here changes that.\n"]

    # 1. tail improvement per run
    def tail(g: pd.DataFrame) -> pd.Series:
        g = g.sort_values("step")
        y, f = g.y.to_numpy(), g.frac.to_numpy()
        i5, i10 = np.argmin(abs(f - 0.95)), np.argmin(abs(f - 0.90))
        dev = g.dev.to_numpy(dtype=float)
        best = int(np.nanargmin(dev)) if np.isfinite(dev).any() else -1
        return pd.Series(dict(final=y[-1], last5=(2 ** (y[i5] - y[-1]) - 1) * 100, last10=(2 ** (y[i10] - y[-1]) - 1) * 100,
                              devbest_frac=f[best] if best >= 0 else np.nan,
                              devbest_minus_final=y[best] - y[-1] if best >= 0 else np.nan))
    t = c.groupby(["tok", "lang", "seed"]).apply(tail).reset_index()
    summ = t.groupby("tok")[["last5", "last10", "devbest_frac", "devbest_minus_final"]].agg(["mean", "min", "max"])
    lines.append("## 1. How much each run was still improving\n")
    lines.append("Relative drop in bits per verse (percent) from 95 % (90 %) of training to the end; dev-best checkpoint "
                 "position and its test value minus the final (log2).\n")
    s = summ.copy()
    s.columns = [f"{x} {y}" for x, y in s.columns]
    lines.append(md(s.reset_index()))
    per_lang = t[t.tok == "byte"].groupby("lang")[["last5", "last10"]].mean().sort_values("last5", ascending=False)
    lines.append("\nByte runs, seed-mean tail improvement per language (percent):\n")
    lines.append(md(per_lang.reset_index()))
    out["tail"] = {tok: dict(last5_mean=float(t[t.tok == tok].last5.mean()), last5_max=float(t[t.tok == tok].last5.max()),
                             share_devbest_final=float((t[t.tok == tok].devbest_frac >= 0.999).mean()))
                   for tok in TOKS}

    # 2. ranking settling
    m = c.groupby(["tok", "frac", "lang"]).y.mean().unstack("lang")
    settle = []
    for tok in TOKS:
        fin = m.loc[(tok, 1.0)]
        for f in sorted(m.loc[tok].index):
            if f >= 0.5:
                settle.append(dict(tok=tok, frac=round(f, 2), rho_vs_final=rho(m.loc[(tok, f)], fin)))
    st = pd.DataFrame(settle).pivot(index="frac", columns="tok", values="rho_vs_final").reset_index()
    lines.append("\n## 2. When the ranking stops changing\n")
    lines.append("Spearman rho between the seed-averaged ranking at each checkpoint and the final ranking.\n")
    lines.append(md(st))
    out["settling"] = st.to_dict(orient="list")
    for tok in TOKS:  # earliest checkpoint from which rho vs final stays >= 0.98
        ok = st[tok].to_numpy() >= 0.98
        bad = np.where(~ok)[0]
        out[f"settle_frac_{tok}"] = float(st["frac"].iloc[bad[-1] + 1]) if len(bad) else float(st["frac"].iloc[0])

    # 3. bounded continuation of byte runs at their last-interval rate
    fin = c[c.frac == 1.0].set_index(["tok", "lang", "seed"]).y
    prev = c[np.isclose(c.frac, 0.95)].set_index(["tok", "lang", "seed"]).y
    rate = (fin - prev)  # log2 change over the last 5 % (negative = still improving)
    bpe_rank = fin.loc["bpe"].groupby("lang").mean()
    morph = feats["morph_type_prereg"]
    cont = []
    base_rank = None
    for k in CONTINUE_K:
        yk = (fin.loc["byte"] + k * rate.loc["byte"]).groupby("lang").mean()
        rk = yk.rank()
        base_rank = rk if base_rank is None else base_rank
        ag = yk[[l for l in yk.index if morph.get(l) == "agglutinative" and l not in NOT_CONFIRMATORY]]
        fu = yk[[l for l in yk.index if morph.get(l) == "fusional" and l not in NOT_CONFIRMATORY]]
        cont.append(dict(k=k, extra_training=f"+{5 * k}%", g1b_rho=rho(bpe_rank, yk), rho_vs_final_byte=rho(base_rank, yk),
                         max_rank_shift=int((rk - base_rank).abs().max()),
                         max_lang_shift_log2=float((yk - fin.loc["byte"].groupby("lang").mean()).abs().max()),
                         raw_aggl_minus_fus=float(ag.mean() - fu.mean()) if len(ag) and len(fu) else float("nan")))
    ct = pd.DataFrame(cont)
    lines.append("\n## 3. If byte runs kept improving at their final rate\n")
    lines.append("Each byte run continues for k more 5 % intervals at its own last-interval rate in log2 bits (an upper "
                 "bound: the cosine schedule is already at its 10 % floor). BPE runs are left at their final value. "
                 "raw_aggl_minus_fus is an unadjusted language-mean contrast (not the H2 model), n/a while one class is "
                 "missing.\n")
    lines.append(md(ct))
    out["continuation"] = ct.to_dict(orient="records")
    out["aggl_fus_shift_max"] = float((ct.raw_aggl_minus_fus - ct.raw_aggl_minus_fus.iloc[0]).abs().max())

    # 4. does the tail track morphology or length?
    lang_tail = t[t.tok == "byte"].groupby("lang").agg(last5=("last5", "mean"), final=("final", "mean"))
    lang_tail["log2_test_bytes"] = np.log2(c[c.tok == "byte"].groupby("lang").test_bytes.first())
    lang_tail["byte_premium"] = feats["byte_premium"].reindex(lang_tail.index)
    lang_tail["morph"] = morph.reindex(lang_tail.index).where(~lang_tail.index.isin(NOT_CONFIRMATORY), "not confirmatory")
    cors = {v: rho(lang_tail.last5, lang_tail[v]) for v in ("final", "log2_test_bytes", "byte_premium")}
    lines.append("\n## 4. Does the remaining improvement track anything?\n")
    lines.append("Spearman rho over languages between the byte runs' last-5 % improvement and: "
                 + "; ".join(f"{k} {v:.2f}" for k, v in cors.items()) + ".\n")
    byclass = lang_tail.groupby("morph").last5.agg(["count", "mean", "min", "max"]).reset_index()
    lines.append(md(byclass))
    out["tail_correlations"] = cors
    out["tail_by_morph"] = byclass.set_index("morph")["mean"].to_dict()

    # seed spread, byte vs bpe (late-settling rankings show up first as seed disagreement)
    sd = fin.groupby(["tok", "lang"]).agg(lambda v: v.max() - v.min()).unstack("tok")
    lines.append("\n## 5. Seed spread at the final checkpoint (max - min log2, per language)\n")
    lines.append(md(sd.sort_values("byte", ascending=False).reset_index()))
    gaps = np.diff(np.sort(fin.loc["byte"].groupby("lang").mean().to_numpy()))
    lines.append(f"\nMedian gap between adjacent byte languages in the ranking: {np.median(gaps):.3f} log2; "
                 f"median byte seed spread {sd['byte'].median():.3f}, BPE {sd['bpe'].median():.3f}.\n")
    out["seed_spread_median"] = dict(byte=float(sd["byte"].median()), bpe=float(sd["bpe"].median()),
                                     adjacent_gap_median=float(np.median(gaps)))

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(lines) + "\n")
    Path(a.json).write_text(json.dumps(out, indent=1, default=float))
    print(Path(a.out).read_text())


if __name__ == "__main__":
    main()
