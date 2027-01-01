#!/usr/bin/env python3
"""Write paper/generated/numbers.tex: every number the paper's prose uses, as \\NumSet{key}{value}.

The text reads them with \\AV{key}; an unknown key prints a red [key] in the draft and stops a \\draftfalse
build, so no number is ever typed into a section by hand (same convention as the authors' ACL template).

    python paper/make_numbers.py                                   # analysis from the `progress` branch
    python paper/make_numbers.py --analysis /path/to/interim/analysis

Sources, all recorded outputs:
  * <analysis>/summary.json, <analysis>/tables/*.csv   the registered pipeline (confirmatory.R, gates.py, ...)
  * results/counterfactual/per_verse_cost/summary.json  scripts/cf_per_verse_cost.py (registered secondary)
  * results/counterfactual/ud_parser_check.md          gold-vs-parsed agreement of each transform
  * paper/figdata/*.json                               exploratory probes (content share, fingerprint, rank stability)
Percentages are changes in bits: 100 * (2**d - 1) for a difference d in log2 bits.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

PAPER = Path(__file__).resolve().parent
REPO = PAPER.parent
sys.path.insert(0, str(PAPER))

V: dict[str, str] = {}


def pct(d):
    return 100.0 * (2.0 ** float(d) - 1.0)


def num(x, nd=1, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "--"
    s = f"{abs(x):,.{nd}f}"
    if x < 0 and float(s.replace(",", "")) != 0:
        return "$-$" + s
    return ("+" if sign and x > 0 else "") + s


def put(key, x, nd=1, sign=False):
    V[key] = num(x, nd, sign) if isinstance(x, (int, float, np.floating, np.integer)) else str(x)


def put_pct(key, d, nd=1, sign=True):
    put(key, pct(d), nd, sign)


def put_ci(key, lo, hi, nd=1):
    """Percent interval from a log2-bits interval, as '[+2.9, +3.3]'."""
    V[key] = f"[{num(pct(lo), nd, True)}, {num(pct(hi), nd, True)}]"


def welch(x, y):
    from scipy import stats
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = x.mean() - y.mean()
    if len(x) < 2 or len(y) < 2:
        return d, np.nan, np.nan
    vx, vy = x.var(ddof=1) / len(x), y.var(ddof=1) / len(y)
    se = math.sqrt(vx + vy)
    df = (vx + vy) ** 2 / (vx ** 2 / (len(x) - 1) + vy ** 2 / (len(y) - 1))
    t = stats.t.ppf(0.975, df)
    return d, d - t * se, d + t * se


def h1b(c, runs, cap):
    h = c["H1b"]
    for p in h["per_size"]:
        s = p["size_mb"]
        put_pct(f"h1b.xov.{s}", p["est"]); put_ci(f"h1b.xov.{s}.ci", *p["ci90"])
        put(f"h1b.xov.{s}.seeds", p["n_seeds"], 0)
    hi = max(pct(p["ci90"][1]) for p in h["per_size"])
    put("h1b.xov.maxhi", hi, 1, True)
    for p in h["secondary"]["sov"]["per_size"]:
        put_pct(f"h1b.sov.{p['size_mb']}", p["est"])
    sl = h["slope_per_doubling"]
    put("h1b.slope", sl["est"], 4); V["h1b.slope.ci"] = f"[{sl['ci95'][0]:.4f}, {sl['ci95'][1]:.4f}]"
    put("h1b.slope.range", pct(sl["est"] * math.log2(100)), 1, True)   # growth over the 100-fold range
    for ps in h["positive_control"]["per_size"]:
        for q in ps["doses"]:
            k = {"localshuffle_p10": "p10", "localshuffle_p25": "p25", "localshuffle": "p100"}[q["variant"]]
            put_pct(f"h1b.shuf.{ps['size_mb']}.{k}", q["est"])
    sizes = {"un-5mb": 5, "un-50mb": 50, "un-500mb": 500}
    r = runs[runs["arm"].isin(sizes) & (runs["tokenizer"] == "bpe") & ~runs["failed"].astype(bool)]
    for arm, s in sizes.items():
        g = r[r["arm"] == arm]
        ctrl = g.loc[g["variant"] == "identity", "mean_log2_bits"]
        for v, k in (("parsenoise", "pn"), ("consistent_head_final", "chf")):
            x = g.loc[g["variant"] == v, "mean_log2_bits"]
            if len(x) and len(ctrl):
                d, lo, hi_ = welch(x, ctrl)
                put_pct(f"h1b.{k}.{s}", d)
                if not math.isnan(lo):
                    put_ci(f"h1b.{k}.{s}.ci", lo, hi_)
    if cap:
        put_pct("cap.40m", cap["d"]); put_pct("cap.10m", cap["d_10m"])
        put("cap.params", cap["n_params"] / 1e6, 0)
    txt = (REPO / "results/counterfactual/ud_parser_check.md").read_text()
    m = re.search(r"\| eng \| xov \| [^|]+\| [^|]+\| [^|]+\| ([\d.]+)% \|", txt)
    put("h1b.gold.agree", float(m.group(1)), 1)
    put("h1b.gold.disagree", 100 - float(m.group(1)), 0)
    dis = []   # confirmatory word-order edits: share of changed gold sentences that differ from predicted parses
    for v in ("sov", "vso", "head_final", "xov"):
        mm = re.search(rf"\| eng \| {v} \| [^|]+\| [^|]+\| [^|]+\| ([\d.]+)% \|", txt)
        dis.append(100 - float(mm.group(1)))
    put("gold.disagree.min", min(dis), 0); put("gold.disagree.max", max(dis), 0)


def h4(c, pvc):
    t4 = c["H4"]
    put("h4.nconf", t4["n_confirmatory"], 0); put("h4.npass", t4["n_pass_both"], 0)
    confs = []
    for t in t4["transforms"]:
        k = f"h4.{t['base']}.{t['variant'].replace('_', '')}"
        s1 = t["step1"]
        put_pct(k, s1["est"]); put_ci(k + ".ci", *s1["ci90"])
        if t["class"] == "confirmatory":
            confs.append(pct(s1["est"]))
            s2 = t["step2"]
            put(k + ".speed", 100 * s2["est"], 2, True)
        if t["class"] == "confirmatory":
            thr = t["speed_threshold"]
    put("h4.conf.min", min(confs), 1, True); put("h4.conf.max", max(confs), 1, True)
    put("h4.speed.margin", 100 * thr, 2)
    sp = [abs(100 * t["step2"]["est"]) for t in t4["transforms"] if t["class"] == "confirmatory"]
    put("h4.speed.max", max(sp), 2)
    h2 = c["H2b"]
    put_pct("h2b.bpe", h2["primary"]["est"]); put_ci("h2b.bpe.ci", *h2["primary"]["ci90"])
    put_pct("h2b.byte", h2["secondary"]["tokenizer_B"]["est"]); put_ci("h2b.byte.ci", *h2["secondary"]["tokenizer_B"]["ci90"])
    fx = h2["secondary_variants"]["flexive"]
    put_pct("h2b.flex.bpe", fx["tokenizer_A"]["est"])
    if "tokenizer_B" in fx:
        put_pct("h2b.flex.byte", fx["tokenizer_B"]["est"]); put_ci("h2b.flex.byte.ci", *fx["tokenizer_B"]["ci90"])
    for r in pvc["registered"]:
        v = r["variant"].replace("_", "")
        for part in ("changed", "unchanged"):
            put(f"pv.{v}.{part}", r[part]["est"], 3, True)
            V[f"pv.{v}.{part}.ci"] = f"[{num(r[part]['lo'], 3, True)}, {num(r[part]['hi'], 3, True)}]"
        put(f"pv.{v}.coverage", 100 * r["coverage"], 0)
    for name, e in pvc.get("exploratory", {}).items():   # exploratory split of changed verses
        v = name.replace("_", "")
        if "parse_stable" in e:
            put(f"pv.{v}.stable", e["parse_stable"]["mean_cost"], 3, True)
            put(f"pv.{v}.sensitive", e["parse_sensitive"]["mean_cost"], 3, True)
        rg = e.get("regression", {})
        if "cost_at_zero_dl_change" in rg:
            put(f"pv.{v}.zerodl", rg["cost_at_zero_dl_change"], 3, True)
            put(f"pv.{v}.r2rel", 100 * rg["r2_of_reliable"], 0)
    ch = [pct(r["changed"]["est"]) for r in pvc["registered"]]
    put("pv.changed.min", min(ch), 1); put("pv.changed.max", max(ch), 1)


def bible(summ, seed, langs):
    c = summ["confirmatory"]
    main = set(langs["lang"])
    names = dict(zip(langs["lang"], langs["name"]))
    names.update({"cmn": "Mandarin", "gug": "Guarani", "mya": "Burmese", "tpi": "Tok Pisin", "amh": "Amharic",
                  "jpn": "Japanese", "kor": "Korean"})
    m = seed[seed["metric"] == "mean_log2_bits"]
    bpe = m[(m["arm"] == "bible") & (m["tokenizer"] == "bpe")].set_index("lang")
    bpe = bpe[bpe.index.isin(main)]
    lo, hi = bpe["mean"].idxmin(), bpe["mean"].idxmax()
    V["bible.best"], V["bible.worst"] = names.get(lo, lo), names.get(hi, hi)
    put("bible.best.v", bpe.loc[lo, "mean"], 3); put("bible.worst.v", bpe.loc[hi, "mean"], 3)
    put("bible.spread", pct(bpe.loc[hi, "mean"] - bpe.loc[lo, "mean"]), 1)
    put("bible.seedsd", float(bpe["sd"].median()), 4)
    put("bible.nlang", len(bpe), 0)
    ng = m[m["arm"] == "bible-ngram-char"].set_index("lang")["mean"]
    d = pd.concat([bpe["mean"].rename("nn"), ng.rename("ng")], axis=1).dropna()
    put("ngram.rho", d["nn"].rank().corr(d["ng"].rank()), 2)
    worse = (d["nn"] - d["ng"]).sort_values(ascending=False)
    worse = worse[worse > 0]
    put("ngram.nworse", len(worse), 0)
    V["ngram.worse.langs"] = ", ".join(names.get(l, l) for l in worse.index)
    gates = {g["gate"]: g for g in summ["gates"]["checks"]}
    put("g1a", gates["G1a"]["value"], 3); put("g1b", gates["G1b"]["value"], 3)
    put("g2", gates["G2"]["value"], 2); put("g2.os", gates["G2"]["secondary_opensubtitles"]["rho"], 2)
    put("g3", gates["G3"]["value"], 3)
    for k in ("H1", "H2"):
        p = c[k]["primary"]
        put_pct(f"{k.lower()}.est", p["est"]); put_ci(f"{k.lower()}.ci", *p["ci90"])
    put("lowpower.sd", c["low_power_rule"]["realized_sd"], 3)
    h3 = c["H3"]["primary"]
    put("h3.writing", h3["delta_adj_r2"]["writing"], 3); put("h3.morph", h3["delta_adj_r2"]["morphology"], 3)
    br = c["baseline_relative"]["y_ngram_char"]["H1"]   # registered refit: neural minus character 5-gram
    put_pct("h1.vsngram", br["est"]); put_ci("h1.vsngram.ci", *br["ci90"])


def exploratory(cs, fp, rs):
    A, B = cs["A"], cs["B"]
    put("cs.bytesratio", A["bytes_ratio"], 1); put("cs.bitsratio", A["bits_ratio"], 2)
    put("cs.elast", A["elasticity"], 2)
    V["cs.elast.ci"] = f"{A['elasticity_ci90'][0]:.2f}--{A['elasticity_ci90'][1]:.2f}"
    for k in ("verse", "language", "interaction"):
        put(f"cs.{k}", 100 * B[k], 1)
        V[f"cs.{k}.ci"] = f"{100 * B['ci90'][k][0]:.1f}--{100 * B['ci90'][k][1]:.1f}"
    put("cs.bytes.language", 100 * B["bytes_split"]["language"], 0)
    C, D, E = cs["C"], cs["D"], cs["E"]
    put("cs.words.r2", 100 * C["verse_r2_english_words"], 0)
    put("cs.inter.bytes.r2", 100 * D["r2_bytes"], 0)
    put("cs.pair.r", C["pairwise_r_centred"]["median"] if isinstance(C["pairwise_r_centred"], dict) else C["pairwise_r_centred"], 2)
    pr = C["pairwise_r_after_length"]
    put("cs.pair.r.after", pr["median"] if isinstance(pr, dict) else pr, 2)
    for k, lab in (("bible-ngram-char", "char5"), ("neural_byte", "nbyte"), ("bible-ngram", "byte5")):
        for part in ("verse", "language", "interaction"):
            put(f"cs.{lab}.{part}", 100 * E[k][part], 0)
    b = fp["bpe"]
    rs_ = {t["a"]: t["r"] for t in b["script"]}
    put("fp.uig", rs_.get("uig", float("nan")), 2); put("fp.arb", rs_.get("arb", float("nan")), 2)
    tr = [t["r"] for t in b["translation"]]
    put("fp.tr.min", min(tr), 2); put("fp.tr.max", max(tr), 2); put("fp.tr.n", len(tr), 0)
    put("fp.other", b["other_languages"]["median"], 2)
    put("fp.svd.share", 100 * b["svd"]["share_of_interaction"], 0); put("fp.svd.r", b["svd"]["r_formal"], 2)
    mr = b["main_reliability"]
    put("fp.reliability", mr["median"] if isinstance(mr, dict) else mr, 2)
    a = rs["A"]["verse+seed"]
    put("rs.width", a["median_ci90_width"], 0); put("rs.pairs", a["pairs"], 0)
    put("rs.resolved", a["pairs_resolved"], 0); put("rs.beyond", a["pairs_beyond_sesoi"], 0)
    pe = {round(p["epoch"]): p["rho"] for p in rs["C"]["per_epoch"]}
    put("rs.epoch2", pe.get(2, float("nan")), 2)
    bd = {p["share"]: p["rho_vs_final"] for p in rs["D"]["budgets"]}
    put("rs.trainbytes", rs["D"]["train_bytes_ratio"], 1)


def changed_share():
    """Share of UN test sentences each H1b variant changes (results/counterfactual/un_h1b_changed_share.md)."""
    rows = [ln.strip().strip("|").split("|") for ln in
            (REPO / "results/counterfactual/un_h1b_changed_share.md").read_text().splitlines() if ln.startswith("|")]
    head = [h.strip() for h in rows[0]]
    for r in rows[2:]:
        r = [x.strip() for x in r]
        if r[0] == "test":
            for key, col in (("xov", "xov"), ("pn", "parsenoise"), ("sov", "sov")):
                put(f"h1b.changed.{key}", float(r[head.index(col)].rstrip("%")), 0)


def progress_analysis(tmp: Path) -> Path:
    import subprocess
    subprocess.run(["git", "-C", str(REPO), "fetch", "-q", "origin", "progress"], check=False)
    tar = subprocess.run(["git", "-C", str(REPO), "archive", "origin/progress", "interim"], check=True,
                         capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=tar, check=True)
    return tmp / "interim" / "analysis"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--analysis", type=Path)
    ap.add_argument("--out", type=Path, default=PAPER / "generated" / "numbers.tex")
    a = ap.parse_args(argv)
    tmp = None
    if a.analysis is None:
        tmp = tempfile.TemporaryDirectory()
        a.analysis = progress_analysis(Path(tmp.name))
    summ = json.loads((a.analysis / "summary.json").read_text())
    t = a.analysis / "tables"
    runs, seed, langs = (pd.read_csv(t / f) for f in ("runs.csv", "seed_summary.csv", "languages_used.csv"))
    cap = (summ.get("capacity") or [None])[0]
    pvc = json.loads((REPO / "results/counterfactual/per_verse_cost/summary.json").read_text())
    fd = PAPER / "figdata"
    cs, fp, rs = (json.loads((fd / f).read_text()) for f in ("content_share.json", "fingerprint.json", "rank_stability.json"))
    put("nruns", summ.get("n_runs", 0), 0)
    h1b(summ["confirmatory"], runs, cap)
    h4(summ["confirmatory"], pvc)
    bible(summ, seed, langs)
    exploratory(cs, fp, rs)
    changed_share()
    lines = ["% Generated by paper/make_numbers.py; do not edit. Read in the text with \\AV{key}."]
    lines += [f"\\NumSet{{{k}}}{{{v}}}" for k, v in sorted(V.items())]
    a.out.write_text("\n".join(lines) + "\n")
    print(f"wrote {a.out.relative_to(REPO)} ({len(V)} keys)")
    if tmp:
        tmp.cleanup()


if __name__ == "__main__":
    main()
