"""Exploratory probe: why the neural BPE models lose to the char 5-gram on cmn, jpn and kor (not registered).

Reads the committed per-verse scores and curves (results/bible/<lang>/bpe/seed*/, results/bible-ngram-char/)
and the built corpus (data/processed/bible/, from `python data/bible/prepare_bible.py all`). For every
language with Bible BPE runs it fits, in memory and on the training books only, two extra Kneser-Ney
models with scdg.ngram (nothing is written under results/):

- a char 8-gram (how far the registered char 5-gram is from saturating), and
- a 4-gram over the run's own BPE tokens (the same tokenizer recipe as scdg.train: byte-level BPE, 4,096,
  trained on train.txt; tokenizer training is deterministic, so test token counts match meta.json).

It then splits the gap, mean log2 bits per held-out verse of the BPE model minus the char 5-gram, into
(neural model - token 4-gram) + (token 4-gram - char 5-gram). It also prints the dev-selected early-stopping
gain from the committed curves, tokenizer composition, and a per-verse split by rare characters for --focus.

    python scripts/cjk_gap_probe.py [--jobs 4] [--csv build/cjk_gap_probe.csv]

About 2 minutes on 4 cores. See docs/exploratory-cjk-gap.md.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import statistics as st
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from scdg.ngram import KneserNey
from scdg.tokenizers import BPETokenizer

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "bible"
RES = ROOT / "results"
FOCUS = ["cmn", "jpn", "kor", "amh", "heb", "eng", "hin", "tur"]
TOKEN_BASE = 0xF0000  # BPE token ids as supplementary private-use code points, so scdg.ngram's char unit applies
RARE = 5  # a character seen fewer than this many times in the training books


def lines(lang: str, split: str) -> list[str]:
    return (DATA / lang / f"{split}.txt").read_text(encoding="utf-8").split("\n")[:-1]


def verse_bits(path: Path) -> dict[str, float]:
    with path.open() as f:
        return {r["verse_id"]: float(r["bits"]) for r in csv.DictReader(f, delimiter="\t")}


def mean_log2(xs) -> float:
    return st.mean(math.log2(x) for x in xs)


def byte_unicode() -> dict[str, int]:
    """GPT-2 byte-level alphabet: displayed character -> byte."""
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs, n = bs[:], 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


def token_kind(tok_str: str, u2b: dict[str, int]) -> str:
    """'char' = exactly one character, 'multi' = several whole characters, 'partial' = not whole characters."""
    try:
        s = bytes(u2b[c] for c in tok_str).decode("utf-8")
    except (UnicodeDecodeError, KeyError):
        return "partial"
    return "char" if len(s) == 1 else "multi"


def fit_lang(lang: str) -> dict:
    tr, te = lines(lang, "train"), lines(lang, "test")
    c8 = KneserNey(8, "char").fit(tr)
    tok = BPETokenizer.train(tr, 4096)
    enc_te = [tok.encode(t) for t in te]
    as_str = lambda ids: "".join(chr(TOKEN_BASE + i) for i in ids)
    t4 = KneserNey(4, "char").fit([as_str(tok.encode(t)) for t in tr])
    u2b = byte_unicode()
    inv = {i: s for s, i in tok.tok.get_vocab().items()}
    vocab_kinds = collections.Counter(token_kind(s, u2b) for s in inv.values() if i_not_special(s))
    test_kinds = collections.Counter(token_kind(inv[i], u2b) for ids in enc_te for i in ids)
    n_tok = sum(test_kinds.values())
    train_chars = collections.Counter("".join(tr))
    return {
        "lang": lang,
        "char8": mean_log2(c8.verse_bits(t) for t in te),
        "tok4": mean_log2(t4.verse_bits(as_str(ids)) for ids in enc_te),
        "char_types": len(train_chars),
        "chars_per_token": sum(map(len, te)) / n_tok,
        "vocab_single_char": vocab_kinds["char"],
        "vocab_partial": vocab_kinds["partial"],
        "test_tok_single_char": test_kinds["char"] / n_tok,
        "test_tok_partial": test_kinds["partial"] / n_tok,
        "rare_verses": [sum(train_chars[c] < RARE for c in t) for t in te],
    }


def i_not_special(s: str) -> bool:
    return not (s.startswith("<|") and s.endswith("|>"))


def curve_stats(lang: str) -> tuple[float, float]:
    """(mean log2 bits/verse at the final checkpoint, at the dev-best checkpoint), averaged over seeds."""
    fin, es = [], []
    for f in sorted((RES / "bible" / lang / "bpe").glob("seed*/curve.jsonl")):
        recs = [json.loads(x) for x in f.open()][1:]
        fin.append(mean_log2(recs[-1]["verse_bits"]))
        es.append(mean_log2(min(recs, key=lambda r: r["dev_bits_total"])["verse_bits"]))
    return st.mean(fin), st.mean(es)


def spearman(a: list[float], b: list[float]) -> float:
    rank = lambda xs: [sorted(xs).index(x) for x in xs]
    return st.correlation(rank(a), rank(b))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--csv", type=Path, help="write the per-language table here")
    args = ap.parse_args()
    if not (DATA / "eng" / "test.txt").exists():
        raise SystemExit("build the corpus first: python data/bible/prepare_bible.py all")

    langs = [d.name for d in sorted((RES / "bible").iterdir())
             if (d / "bpe").is_dir() and (DATA / d.name / "test.txt").exists()
             and (RES / "bible-ngram-char" / d.name / "byte/seed0/verse_bits.tsv").exists()]
    with ProcessPoolExecutor(args.jobs) as ex:
        fits = dict(zip(langs, ex.map(fit_lang, langs)))

    rows = []
    for lang in langs:
        f = fits[lang]
        ids = (DATA / lang / "test_ids.txt").read_text().split("\n")[:-1]
        seeds = [verse_bits(p) for p in sorted((RES / "bible" / lang / "bpe").glob("seed*/verse_bits.tsv"))]
        bpe = {v: st.mean(s[v] for s in seeds) for v in ids}
        ch = verse_bits(RES / "bible-ngram-char" / lang / "byte/seed0/verse_bits.tsv")
        nb, c5 = mean_log2(bpe[v] for v in ids), mean_log2(ch[v] for v in ids)
        fin, es = curve_stats(lang)
        per_verse = [math.log2(bpe[v] / ch[v]) for v in ids]
        rare = [g for g, r in zip(per_verse, f["rare_verses"]) if r > 0]
        rows.append({
            "lang": lang, "bpe": nb, "char5": c5, "gap": nb - c5,
            "neural_minus_tok4": nb - f["tok4"], "tok4_minus_char5": f["tok4"] - c5, "char5_minus_char8": c5 - f["char8"],
            "dev_es_gain": fin - es, "bpe_wins_share": sum(g < 0 for g in per_verse) / len(per_verse),
            "rare_char_verses": len(rare), "gap_rare_char_verses": st.mean(rare) if rare else float("nan"),
            **{k: f[k] for k in ("char_types", "chars_per_token", "vocab_single_char", "vocab_partial",
                                 "test_tok_single_char", "test_tok_partial")},
        })
    rows.sort(key=lambda r: -r["gap"])

    print(f"{len(rows)} languages. Mean log2 bits per held-out verse; gap = BPE model - char 5-gram (>0: BPE loses)\n")
    print(f"{'lang':9}{'gap':>7}{'nn-tok4':>8}{'tok4-c5':>8}{'c5-c8':>7}{'ES':>6}{'ch/tok':>7}{'types':>6}{'win':>5}")
    for r in rows:
        print(f"{r['lang']:9}{r['gap']:+7.3f}{r['neural_minus_tok4']:+8.3f}{r['tok4_minus_char5']:+8.3f}"
              f"{r['char5_minus_char8']:+7.3f}{r['dev_es_gain']:6.3f}{r['chars_per_token']:7.2f}{r['char_types']:6}"
              f"{r['bpe_wins_share']:5.2f}")
    g = [r["gap"] for r in rows]
    for k in ("neural_minus_tok4", "tok4_minus_char5", "char5_minus_char8", "chars_per_token"):
        v = [r[k] for r in rows]
        print(f"gap vs {k}: Spearman {spearman(g, v):+.2f}, SD of term {st.stdev(v):.3f}")
    print(f"SD of gap {st.stdev(g):.3f}")

    print("\nTokenizer and rare characters (focus languages):")
    for r in rows:
        if r["lang"] in FOCUS:
            print(f"  {r['lang']}: vocab single-char {r['vocab_single_char']}, partial {r['vocab_partial']}; test tokens "
                  f"single-char {r['test_tok_single_char']:.2f}, partial {r['test_tok_partial']:.2f}; verses with a char seen "
                  f"<{RARE}x in training {r['rare_char_verses']} (gap {r['gap_rare_char_verses']:+.3f} vs mean {r['gap']:+.3f})")

    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
