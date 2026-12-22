"""Exploratory probe: tokenizer (byte vs BPE), script and translation-choice effects in the Bible arm.

Not part of the registered analysis, and not a gate computation. Reads the committed per-verse scores
(results/bible/<lang>/{bpe,byte}/seed*/, results/bible-xt/, results/bible-ngram{,-char}/) and the built corpus
(data/processed/bible/, from `python data/bible/prepare_bible.py all`), and prints four sections:

A. Neural byte vs BPE, for every language with both: seed-mean log2 bits per verse, ranks, the byte - BPE gap,
   and its split against the char 5-gram (byte - char5 and BPE - char5), with bytes per character, the last-20%
   improvement of each model (is the byte model undertrained, and equally so everywhere?) and the within-language
   correlation of the per-verse gap with the share of multi-byte UTF-8 bytes in the verse.
B. All languages: rank under BPE, byte 5-gram and char 5-gram, the largest movers, and how the byte 5-gram's
   excess over the char 5-gram tracks bytes per character.
C. Script controls (uig vs uig-latn, arb vs arb-latn) under BPE, the char 5-gram and the byte 5-gram, plus the
   per-verse link between the Uyghur Latin - Arabic gap and capital letters (Arabic script has no case).
D. Translation choice: the 8 G3 second translations under the char and byte 5-grams, neural BPE where runs
   exist, rank shifts among the main-arm languages, and a char 5-gram variance-share proxy (NOT gate G3).

    python scripts/script_translation_probe.py [--json build/script_translation_probe.json]

Outcome throughout: mean over held-out verses of log2 bits per verse (lower = easier). See
docs/exploratory-script-translation.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "bible"
RES = ROOT / "results"
SCRIPT_PAIRS = [("uig", "uig-latn"), ("arb", "arb-latn")]
SESOI = 0.07
COV = {
    r["lang"]: {k: float(r[k]) for k in ("word_types", "mattr")}
    for r in csv.DictReader((ROOT / "data" / "bible" / "covariates.csv").open())
}


def load(arm: str, lang: str, tok: str) -> list[dict[str, tuple[float, int, int]]]:
    out = []
    for p in sorted((RES / arm / lang / tok).glob("seed*/verse_bits.tsv")):
        with p.open() as f:
            out.append(
                {
                    r["verse_id"]: (float(r["bits"]), int(r["tokens"]), int(r["bytes"]))
                    for r in csv.DictReader(f, delimiter="\t")
                }
            )
    return out


def run_mean(run: dict) -> float:
    return st.mean(math.log2(b[0]) for b in run.values())


def seed_mean(runs: list[dict]) -> float | None:
    return st.mean(run_mean(r) for r in runs) if runs else None


def verse_log2(runs: list[dict]) -> dict[str, float]:
    """Per-verse log2 of the seed-mean bits."""
    return {v: math.log2(st.mean(r[v][0] for r in runs)) for v in runs[0]}


def text(lang: str) -> dict[str, str]:
    d = DATA / lang
    ids = (d / "test_ids.txt").read_text(encoding="utf-8").split("\n")[:-1]
    lines = (d / "test.txt").read_text(encoding="utf-8").split("\n")[:-1]
    return dict(zip(ids, lines))


def pearson(a: list[float], b: list[float]) -> float:
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else float("nan")


def ols_slope(x: list[float], y: list[float]) -> float:
    mx, my = st.mean(x), st.mean(y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum(
        (a - mx) ** 2 for a in x
    )


def share(deltas: list[float], lang_means: list[float]) -> float:
    """Method-of-moments translation share: var_tr = mean(d^2)/2; language variance net of var_tr (floored at 0)."""
    var_tr = st.mean(d * d for d in deltas) / 2
    var_lang = max(st.variance(lang_means) - var_tr, 0.0)
    return var_tr / (var_tr + var_lang) if var_tr + var_lang else float("nan")


def ranks(vals: dict[str, float]) -> dict[str, int]:
    return {k: i for i, k in enumerate(sorted(vals, key=vals.get), 1)}


def spearman(a: dict[str, float], b: dict[str, float]) -> float:
    keys = sorted(set(a) & set(b))
    ra, rb = ranks({k: a[k] for k in keys}), ranks({k: b[k] for k in keys})
    return pearson([ra[k] for k in keys], [rb[k] for k in keys])


def curve_gain(lang: str, tok: str, start: float = 0.8) -> float:
    """Mean over seeds of the drop in mean log2 verse bits from fraction `start` of training to the end."""
    gains = []
    for p in sorted((RES / "bible" / lang / tok).glob("seed*/curve.jsonl")):
        recs = [json.loads(x) for x in p.open()]
        m = [st.mean(math.log2(b) for b in r["verse_bits"]) for r in recs]
        i = round(start * (len(m) - 1))
        gains.append(m[i] - m[-1])
    return st.mean(gains)


def section_a(out: dict) -> None:
    langs = sorted(
        p.parent.name
        for p in (RES / "bible").glob("*/byte")
        if load("bible", p.parent.name, "bpe")
    )
    rows = []
    for lang in langs:
        bpe, byt = load("bible", lang, "bpe"), load("bible", lang, "byte")
        c5 = run_mean(load("bible-ngram-char", lang, "byte")[0])
        t = text(lang)
        nbytes = sum(len(s.encode()) for s in t.values())
        nchar = sum(len(s) for s in t.values())
        vb, vy = verse_log2(bpe), verse_log2(byt)
        vs = [v for v in vb if t.get(v)]
        mb_share = [
            sum(len(c.encode()) for c in t[v] if ord(c) > 127) / len(t[v].encode())
            for v in vs
        ]
        gap_v = [vy[v] - vb[v] for v in vs]
        rows.append(
            {
                "lang": lang,
                "word_types": COV[lang]["word_types"],
                "mattr": COV[lang]["mattr"],
                "n_bpe": len(bpe),
                "n_byte": len(byt),
                "bpe": seed_mean(bpe),
                "byte": seed_mean(byt),
                "byte_sd": st.pstdev([run_mean(r) for r in byt]),
                "char5": c5,
                "bytes_per_char": nbytes / nchar,
                "bpe_gain_last20": curve_gain(lang, "bpe"),
                "byte_gain_last20": curve_gain(lang, "byte"),
                "r_gap_multibyte": pearson(mb_share, gap_v)
                if st.pstdev(mb_share) > 0
                else float("nan"),
            }
        )
    for r in rows:
        r["gap"] = r["byte"] - r["bpe"]
        r["byte_minus_char5"] = r["byte"] - r["char5"]
        r["bpe_minus_char5"] = r["bpe"] - r["char5"]
    rb, ry = (
        ranks({r["lang"]: r["bpe"] for r in rows}),
        ranks({r["lang"]: r["byte"] for r in rows}),
    )
    for r in rows:
        r["rank_bpe"], r["rank_byte"] = rb[r["lang"]], ry[r["lang"]]
    lb = [math.log2(r["bytes_per_char"]) for r in rows]
    summ = {
        "n": len(rows),
        "spearman_bpe_byte": spearman(
            {r["lang"]: r["bpe"] for r in rows}, {r["lang"]: r["byte"] for r in rows}
        ),
        "r_gap_log2_bytes_per_char": pearson(lb, [r["gap"] for r in rows]),
        "r_byte_minus_char5_log2_bpc": pearson(
            lb, [r["byte_minus_char5"] for r in rows]
        ),
        "r_bpe_minus_char5_log2_bpc": pearson(lb, [r["bpe_minus_char5"] for r in rows]),
        "slope_byte_minus_char5_per_log2_bpc": ols_slope(
            lb, [r["byte_minus_char5"] for r in rows]
        ),
        "r_bpe_minus_char5_mattr": pearson(
            [r["mattr"] for r in rows], [r["bpe_minus_char5"] for r in rows]
        ),
        "r_gap_mattr": pearson([r["mattr"] for r in rows], [r["gap"] for r in rows]),
    }
    out["A_byte_vs_bpe"] = {"rows": rows, "summary": summ}
    print(f"## A. Neural byte vs BPE ({len(rows)} languages with both)\n")
    print(
        "| lang | BPE (rank) | byte (rank) | byte - BPE | byte - char5 | BPE - char5 | bytes/char | "
        "last-20% gain BPE / byte | r(verse gap, multi-byte share) |"
    )
    print("|---|---|---|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: r["gap"]):
        print(
            f"| {r['lang']} | {r['bpe']:.3f} ({r['rank_bpe']}) | {r['byte']:.3f} ({r['rank_byte']}) | "
            f"{r['gap']:+.3f} | {r['byte_minus_char5']:+.3f} | {r['bpe_minus_char5']:+.3f} | "
            f"{r['bytes_per_char']:.2f} | {r['bpe_gain_last20']:+.3f} / {r['byte_gain_last20']:+.3f} | "
            f"{r['r_gap_multibyte']:+.2f} |"
        )
    print(
        f"\nSpearman BPE vs byte ranking: {summ['spearman_bpe_byte']:.3f}. Pearson r with log2 bytes/char: "
        f"byte - BPE {summ['r_gap_log2_bytes_per_char']:.2f}, byte - char5 {summ['r_byte_minus_char5_log2_bpc']:.2f}, "
        f"BPE - char5 {summ['r_bpe_minus_char5_log2_bpc']:.2f}. Slope of byte - char5 per doubling of bytes/char: "
        f"{summ['slope_byte_minus_char5_per_log2_bpc']:+.3f}. Pearson r with word MATTR (training text): "
        f"BPE - char5 {summ['r_bpe_minus_char5_mattr']:.2f}, byte - BPE {summ['r_gap_mattr']:.2f}.\n"
    )


def section_b(out: dict) -> dict[str, dict[str, float]]:
    langs = sorted(
        p.name
        for p in (RES / "bible").iterdir()
        if "-" not in p.name and load("bible", p.name, "bpe")
    )
    m = {"bpe": {}, "byte5": {}, "char5": {}, "bpc": {}}
    for lang in langs:
        m["bpe"][lang] = seed_mean(load("bible", lang, "bpe"))
        m["byte5"][lang] = run_mean(load("bible-ngram", lang, "byte")[0])
        m["char5"][lang] = run_mean(load("bible-ngram-char", lang, "byte")[0])
        t = text(lang)
        m["bpc"][lang] = sum(len(s.encode()) for s in t.values()) / sum(
            len(s) for s in t.values()
        )
    rk = {k: ranks(m[k]) for k in ("bpe", "byte5", "char5")}
    excess = [m["byte5"][l] - m["char5"][l] for l in langs]
    summ = {
        "n": len(langs),
        "spearman_bpe_byte5": spearman(m["bpe"], m["byte5"]),
        "spearman_bpe_char5": spearman(m["bpe"], m["char5"]),
        "spearman_byte5_char5": spearman(m["byte5"], m["char5"]),
        "r_byte5_excess_log2_bpc": pearson(
            [math.log2(m["bpc"][l]) for l in langs], excess
        ),
    }
    movers = sorted(langs, key=lambda l: -abs(rk["bpe"][l] - rk["byte5"][l]))[:10]
    out["B_all_languages"] = {"means": m, "ranks": rk, "summary": summ}
    print(
        f"## B. All {len(langs)} main-arm languages: BPE vs byte 5-gram vs char 5-gram\n"
    )
    print(
        f"Spearman: BPE-byte5 {summ['spearman_bpe_byte5']:.3f}, BPE-char5 {summ['spearman_bpe_char5']:.3f}, "
        f"byte5-char5 {summ['spearman_byte5_char5']:.3f}. r(byte5 - char5, log2 bytes/char) = "
        f"{summ['r_byte5_excess_log2_bpc']:.2f}.\n"
    )
    print(
        "Largest BPE vs byte 5-gram rank moves: "
        + ", ".join(
            f"{l} {rk['bpe'][l]}->{rk['byte5'][l]} (char5 {rk['char5'][l]}, {m['bpc'][l]:.2f} B/char)"
            for l in movers
        )
        + "\n"
    )
    for lang in ("hin", "urd", "pol"):
        print(
            f"- {lang}: BPE rank {rk['bpe'][lang]}, byte5 {rk['byte5'][lang]}, char5 {rk['char5'][lang]} of {len(langs)}"
        )
    print()
    return m


def section_c(out: dict) -> None:
    print("## C. Script controls (same text, different script)\n")
    print(
        "| pair | model | native | Latin | Latin - native | verses Latin costlier | tokens/verse native, Latin |"
    )
    print("|---|---|---|---|---|---|---|")
    res = {}
    for nat, lat in SCRIPT_PAIRS:
        for arm, tok, name in (
            ("bible", "bpe", "BPE"),
            ("bible", "byte", "byte"),
            ("bible-ngram-char", "byte", "char 5-gram"),
            ("bible-ngram", "byte", "byte 5-gram"),
        ):
            a, b = load(arm, nat, tok), load(arm, lat, tok)
            if not a or not b:
                continue
            va, vb = verse_log2(a), verse_log2(b)
            d = [vb[v] - va[v] for v in va]
            row = {
                "native": seed_mean(a),
                "latin": seed_mean(b),
                "diff": seed_mean(b) - seed_mean(a),
                "native_seeds": [run_mean(r) for r in a],
                "latin_seeds": [run_mean(r) for r in b],
                "share_latin_costlier": sum(x > 0 for x in d) / len(d),
                "tok_native": st.mean(x[1] for x in a[0].values()),
                "tok_latin": st.mean(x[1] for x in b[0].values()),
            }
            res[f"{nat}/{lat}/{name}"] = row
            print(
                f"| {nat} vs {lat} | {name} ({len(a)}+{len(b)} runs) | {row['native']:.3f} | {row['latin']:.3f} | "
                f"{row['diff']:+.3f} | {row['share_latin_costlier']:.2f} | {row['tok_native']:.1f}, {row['tok_latin']:.1f} |"
            )
    # Uyghur: Latin script has case, Arabic script does not.
    t = text("uig-latn")
    caps = {v: sum(c.isupper() for c in s) for v, s in t.items()}
    for arm, tok, name in (
        ("bible", "bpe", "BPE"),
        ("bible-ngram-char", "byte", "char 5-gram"),
    ):
        va, vb = (
            verse_log2(load(arm, "uig", tok)),
            verse_log2(load(arm, "uig-latn", tok)),
        )
        vs = [v for v in va if v in caps]
        d = [vb[v] - va[v] for v in vs]
        nocap = [x for v, x in zip(vs, d) if caps[v] == 0]
        res[f"uig_caps/{name}"] = {
            "r": pearson([caps[v] for v in vs], d),
            "mean_diff_no_caps": st.mean(nocap) if nocap else None,
            "n_no_caps": len(nocap),
        }
        print(
            f"\nuig-latn - uig per verse vs capital letters in the verse ({name}): r = {res[f'uig_caps/{name}']['r']:.2f}; "
            f"mean gap on the {len(nocap)} verses with no capitals {st.mean(nocap) if nocap else float('nan'):+.3f}"
        )
    out["C_script_controls"] = res
    print()


def section_d(out: dict, m: dict[str, dict[str, float]]) -> None:
    xt = [
        r["lang"]
        for r in csv.DictReader(
            (ROOT / "data" / "bible" / "extra_translations.csv").open()
        )
    ]
    rows = []
    for x in xt:
        base = x.split("__")[0]
        r = {
            "lang": x,
            "base": base,
            "char5": run_mean(load("bible-ngram-char", x, "byte")[0])
            - m["char5"][base],
            "byte5": run_mean(load("bible-ngram", x, "byte")[0]) - m["byte5"][base],
        }
        nx = load("bible-xt", x, "bpe")
        r["bpe_runs"] = len(nx)
        r["bpe"] = seed_mean(nx) - m["bpe"][base] if nx else None
        swapped = dict(m["char5"])
        swapped[base] += r["char5"]
        r["char5_rank_main"], r["char5_rank_swapped"] = (
            ranks(m["char5"])[base],
            ranks(swapped)[base],
        )
        rows.append(r)
    langs = list(m["char5"])
    # Exploratory variance-share proxy on the char 5-gram (one "seed", no seed noise): between-translation
    # variance from the 8 pairs (mean d^2 / 2); language variance = variance of the main-arm means minus the
    # translation variance those single-translation means carry. NOT the registered G3 (BPE, 3 seeds).
    var_tr = st.mean(r["char5"] ** 2 for r in rows) / 2
    var_lang = st.variance([m["char5"][l] for l in langs]) - var_tr
    share_c5 = share([r["char5"] for r in rows], [m["char5"][l] for l in langs])
    # BPE-scale proxy: neural BPE deltas where runs exist, char5 deltas otherwise (the two neural pairs track
    # char5 within 0.01), against the BPE language means. Bootstrap over the 8 pairs and the languages.
    d_mix = [r["bpe"] if r["bpe"] is not None else r["char5"] for r in rows]
    share_bpe = share(d_mix, [m["bpe"][l] for l in langs])
    rng = random.Random(0)
    boot = sorted(
        share(
            [rng.choice(d_mix) for _ in d_mix],
            [m["bpe"][rng.choice(langs)] for _ in langs],
        )
        for _ in range(2000)
    )
    var_lang_bpe = st.variance([m["bpe"][l] for l in langs])
    summ = {
        "char5_var_translation": var_tr,
        "char5_var_language": var_lang,
        "char5_share_proxy": share_c5,
        "bpe_scale_share_proxy": share_bpe,
        "bpe_scale_share_ci": [boot[49], boot[1949]],
        "char5_range": max(m["char5"].values()) - min(m["char5"].values()),
        "bpe_range": max(m["bpe"].values()) - min(m["bpe"].values()),
        "bpe_sd_languages": math.sqrt(var_lang_bpe),
        "n_abs_char5_ge_sesoi": sum(abs(r["char5"]) >= SESOI for r in rows),
    }
    out["D_translation_choice"] = {"rows": rows, "summary": summ}
    print(
        "## D. Translation choice (G3 second translations; exploratory, not the gate)\n"
    )
    print(
        "| second translation | char5 delta | byte5 delta | BPE delta (runs) | char5 rank main -> swapped |"
    )
    print("|---|---|---|---|---|")
    for r in rows:
        bpe = (
            f"{r['bpe']:+.3f} ({r['bpe_runs']})" if r["bpe"] is not None else "n/a (0)"
        )
        print(
            f"| {r['lang']} | {r['char5']:+.3f} | {r['byte5']:+.3f} | {bpe} | "
            f"{r['char5_rank_main']} -> {r['char5_rank_swapped']} of {len(langs)} |"
        )
    print(
        f"\n|delta| >= SESOI ({SESOI}) under char5: {summ['n_abs_char5_ge_sesoi']} of {len(rows)}. Char5 range across "
        f"languages {summ['char5_range']:.3f}; BPE range {summ['bpe_range']:.3f}, SD {summ['bpe_sd_languages']:.3f}."
    )
    print(
        f"Variance-share proxies (NOT G3; G3 fails if the registered BPE share is >= 0.20): char5 only "
        f"{share_c5:.2f} (translation {var_tr:.4f}, language {var_lang:.4f}); BPE scale (neural deltas where run, "
        f"else char5) {share_bpe:.2f}, 95% bootstrap {boot[49]:.2f}-{boot[1949]:.2f}.\n"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", type=Path, help="write all numbers here")
    args = ap.parse_args()
    out: dict = {}
    section_a(out)
    m = section_b(out)
    section_c(out)
    section_d(out, m)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
