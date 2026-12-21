"""Exploratory probe of surprising Bible-arm language rankings (not part of the registered analysis).

Reads the committed per-verse scores (results/bible/<lang>/bpe/seed*/, results/bible-ngram{,-char}/)
and the built corpus (data/processed/bible/, from `python data/bible/prepare_bible.py all`), and
prints, per language with Bible BPE runs:

- mean log2 bits per held-out verse and its rank under the BPE model (mean over seeds), the byte
  5-gram and the char 5-gram;
- test-book length relative to English in characters, and the same ratio on the training books;
- bits per character (BPE model and char 5-gram);
- the translation's style from data/bible/selection.csv.

Then the G3 second translations under the char 5-gram, and per-verse paired gaps for chosen pairs.
Write the table with --csv. Everything here is exploratory; see docs/exploratory-rankings.md.

    python scripts/ranking_probe.py [--csv build/ranking_probe.csv]
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "bible"
RES = ROOT / "results"
PAIRS = [("pes", "urd"), ("ind", "jav"), ("ory", "hin"), ("ory", "ben"), ("ory", "tel")]
XT = ["hin", "ind", "tam", "eng", "spa", "vie", "swh", "cmn"]


def verse_bits(path: Path) -> dict[str, float]:
    with path.open() as f:
        return {r["verse_id"]: float(r["bits"]) for r in csv.DictReader(f, delimiter="\t")}


def lines(lang: str, split: str) -> list[str]:
    return (DATA / lang / f"{split}.txt").read_text(encoding="utf-8").split("\n")[:-1]


def bpe_bits(lang: str) -> tuple[dict[str, float], int]:
    seeds = [verse_bits(p) for p in sorted((RES / "bible" / lang / "bpe").glob("seed*/verse_bits.tsv"))]
    return {v: st.mean(s[v] for s in seeds) for v in seeds[0]}, len(seeds)


def mean_log2(b: dict[str, float]) -> float:
    return st.mean(math.log2(x) for x in b.values())


def ranks(rows: list[dict], key: str) -> None:
    for i, r in enumerate(sorted(rows, key=lambda r: r[key]), 1):
        r["rank_" + key] = i


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", type=Path, help="write the per-language table here")
    args = ap.parse_args()
    if not (DATA / "eng" / "test.txt").exists():
        raise SystemExit("build the corpus first: python data/bible/prepare_bible.py all")

    style = {r["lang"]: r["style"] for r in csv.DictReader((ROOT / "data/bible/selection.csv").open())}
    eng_te, eng_tr = lines("eng", "test"), lines("eng", "train")
    eng_te_c, eng_tr_c = sum(map(len, eng_te)), sum(map(len, eng_tr))
    rows = []
    for d in sorted((RES / "bible").iterdir()):
        if not (d / "bpe").is_dir():
            continue
        lang = d.name
        bpe, n_seeds = bpe_bits(lang)
        ng = verse_bits(RES / "bible-ngram" / lang / "byte/seed0/verse_bits.tsv")
        ch = verse_bits(RES / "bible-ngram-char" / lang / "byte/seed0/verse_bits.tsv")
        te, tr = lines(lang, "test"), lines(lang, "train")
        chars = st.mean(map(len, te))
        rows.append({
            "lang": lang, "style": style.get(lang, ""), "seeds": n_seeds,
            "bpe": mean_log2(bpe), "byte5g": mean_log2(ng), "char5g": mean_log2(ch),
            "test_len_vs_eng": sum(map(len, te)) / eng_te_c,
            "train_len_vs_eng": sum(map(len, tr)) / eng_tr_c,
            "bpe_bits_per_char": st.mean(bpe.values()) / chars,
            "char5g_bits_per_char": st.mean(ch.values()) / chars,
        })
    for k in ("bpe", "byte5g", "char5g"):
        ranks(rows, k)
    n = len(rows)
    print(f"{n} languages with Bible BPE runs (ranks out of {n}; 1 = fewest bits)\n")
    hdr = f"{'lang':5} {'style':14}{'sd':>3}{'bpe':>7}{'rk':>3}{'byte5g':>7}{'rk':>3}{'char5g':>7}{'rk':>3}" \
          f"{'len_te':>7}{'len_tr':>7}{'b/ch':>6}{'c5/ch':>6}"
    print(hdr)
    for r in sorted(rows, key=lambda r: r["bpe"]):
        print(f"{r['lang']:5} {r['style']:14}{r['seeds']:3}{r['bpe']:7.3f}{r['rank_bpe']:3}{r['byte5g']:7.3f}"
              f"{r['rank_byte5g']:3}{r['char5g']:7.3f}{r['rank_char5g']:3}{r['test_len_vs_eng']:7.2f}"
              f"{r['train_len_vs_eng']:7.2f}{r['bpe_bits_per_char']:6.2f}{r['char5g_bits_per_char']:6.2f}")
    by_style: dict[str, list[int]] = {}
    for r in rows:
        by_style.setdefault(r["style"], []).append(r["rank_bpe"])
    print("\nmean BPE rank by translation style:",
          ", ".join(f"{k} {st.mean(v):.1f} (n={len(v)})" for k, v in sorted(by_style.items())))

    print("\nG3 second translations, char 5-gram mean log2 bits/verse (main -> second):")
    for base in XT:
        xt = next((p.name for p in (RES / "bible-ngram-char").iterdir() if p.name.startswith(base + "__")), None)
        if xt is None:
            continue
        a = mean_log2(verse_bits(RES / "bible-ngram-char" / base / "byte/seed0/verse_bits.tsv"))
        b = mean_log2(verse_bits(RES / "bible-ngram-char" / xt / "byte/seed0/verse_bits.tsv"))
        print(f"  {base:4} {a:.3f} -> {xt:14} {b:.3f}  diff {b - a:+.3f}")

    print("\nPer-verse paired gaps, BPE model, log2(bits_a / bits_b):")
    ids = (DATA / "eng" / "test_ids.txt").read_text().split("\n")[: len(eng_te)]
    for a, b in PAIRS:
        if not (RES / "bible" / a / "bpe").is_dir() or not (RES / "bible" / b / "bpe").is_dir():
            continue
        ba, bb = bpe_bits(a)[0], bpe_bits(b)[0]
        d = sorted(math.log2(ba[i] / bb[i]) for i in ids)
        print(f"  {a}-{b}: mean {st.mean(d):+.3f}, median {st.median(d):+.3f}, "
              f"share of verses where {a} costs more {sum(x > 0 for x in d) / len(d):.2f}")

    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
