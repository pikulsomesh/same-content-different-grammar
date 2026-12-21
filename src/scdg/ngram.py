"""Non-neural compression baseline: an interpolated modified Kneser-Ney byte n-gram model.

Registered secondary outcome (prereg section 5, "Compression baseline"; reviewer item C1): a
Kneser-Ney-smoothed byte 5-gram model per language, trained on the same training books and scored on
the same held-out verses as the neural models. The analysis reports the Spearman correlation between
its ranking and the neural ranking, and refits H1-H3 on neural minus baseline log2 bits.

The model sees each verse exactly as the byte-level neural model does: ``[EOS] bytes [EOS]``, with no
context across verses. It predicts every byte of the verse and the closing EOS (257 symbols); the
opening EOS is context only and is a separate symbol here (BOS), so n-grams that start a verse keep
their raw counts, as in standard Kneser-Ney with a sentence-start marker. Near the start of a verse the
history is shorter than ``order - 1``, and the model of that shorter order is used. Smoothing follows
Chen & Goodman (1998): three discounts per order estimated from counts-of-counts, continuation counts
for every order below the highest, and interpolation down to a uniform distribution over 257 symbols.
Nothing is tuned, so there is nothing to select on held-out text.

    python -m scdg.ngram --data data/processed/bible/eng --out results/bible-ngram/eng/byte/seed0

writes ``meta.json``, ``curve.jsonl`` (step 0 = uniform model, step 1 = trained model, each with
per-verse ``verse_bits``) and ``verse_bits.tsv``, the same files as ``scdg.train``.

``--unit char`` (exploratory, not registered) runs the same model over Unicode characters. A byte
5-gram sees about 1.7 characters of context in a 3-byte script (Devanagari, Thai, Myanmar) and 5 in
ASCII, so its ranking carries a writing-system penalty of its own; the character model removes that
asymmetry. Characters never seen in training are coded as an escape symbol plus 8 bits per UTF-8 byte.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path

from .data import load_split


def _git_sha() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL,
                                       cwd=Path(__file__).resolve().parent).strip()
    except (OSError, subprocess.CalledProcessError):
        return None

EOS = 256           # the trainer's byte-tokenizer EOS id; predicted at the end of every verse
BOS = 257           # verse-opening EOS, used only as context
VOCAB = 257         # predicted symbols: 256 bytes + EOS
DEFAULT_ORDER = 5   # registered value
# character unit (exploratory): sentinels are Unicode noncharacters, never in the text
CHAR_BOS, CHAR_EOS = chr(0x10FFFE), chr(0x10FFFF)


def encode(text: str, unit: str = "byte") -> str:
    """A verse as a string of symbols: BOS, its UTF-8 bytes (or characters), EOS.

    Each symbol is one code point, so n-gram keys are plain substrings.
    """
    if unit == "char":
        return CHAR_BOS + text + CHAR_EOS
    return chr(BOS) + text.encode("utf-8").decode("latin-1") + chr(EOS)


def _discounts(counts: Counter) -> tuple[float, float, float]:
    """Chen & Goodman modified-KN discounts D1, D2, D3+ from counts-of-counts."""
    n = Counter(c for c in counts.values() if c <= 4)
    n1, n2, n3, n4 = (n.get(i, 0) for i in (1, 2, 3, 4))
    if min(n1, n2, n3, n4) > 0:
        y = n1 / (n1 + 2 * n2)
        d = (1 - 2 * y * n2 / n1, 2 - 3 * y * n3 / n2, 3 - 4 * y * n4 / n3)
        if all(0 < x <= k + 1 for k, x in enumerate(d)):
            return d
    # Degenerate counts-of-counts (the byte unigram level, where every count is large, or tiny test
    # corpora): one absolute discount, kept positive so every symbol keeps probability mass.
    y = n1 / (n1 + 2 * n2) if n1 + 2 * n2 > 0 else 0.5
    y = min(max(y, 0.1), 0.9)
    return (y, y, y)


class KneserNey:
    """Interpolated modified Kneser-Ney n-gram model over the symbols of :func:`encode`."""

    def __init__(self, order: int = DEFAULT_ORDER, unit: str = "byte"):
        if order < 1:
            raise ValueError("order must be >= 1")
        if unit not in ("byte", "char"):
            raise ValueError("unit must be byte or char")
        self.order, self.unit = order, unit
        self.bos = chr(BOS) if unit == "byte" else CHAR_BOS

    def fit(self, texts: list[str]) -> "KneserNey":
        seqs = [encode(t, self.unit) for t in texts]
        if self.unit == "byte":
            self.vocab = VOCAB
        else:
            # characters seen in training + EOS + one escape symbol for unseen characters, which are
            # then spelled out at 8 bits per UTF-8 byte (so the code stays a proper code length)
            self.charset = set("".join(texts))
            self.vocab = len(self.charset) + 2
        n = self.order
        raw: list[Counter] = [Counter() for _ in range(n + 1)]  # raw[k]: k-grams ending in a predicted symbol
        for s in seqs:
            L = len(s)
            for i in range(1, L):  # position i is predicted (never the opening BOS)
                for k in range(1, min(n, i + 1) + 1):
                    raw[k][s[i - k + 1:i + 1]] += 1
        # KN counts: highest order raw; lower orders count distinct left contexts, except n-grams
        # that start at the verse start (they have no left context) keep raw counts
        kn: list[Counter] = [Counter() for _ in range(n + 1)]
        kn[n] = raw[n]
        for k in range(1, n):
            c = Counter()
            for g in raw[k + 1]:
                c[g[1:]] += 1
            for g, v in raw[k].items():
                if g[0] == self.bos:
                    c[g] = v
            kn[k] = c
        self.counts = kn
        self.disc = [None] + [_discounts(kn[k]) for k in range(1, n + 1)]
        # per history: total count, and the discount mass it frees (D1*N1 + D2*N2 + D3*N3+)
        self.hist: list[dict] = [None]  # type: ignore[list-item]
        for k in range(1, n + 1):
            d1, d2, d3 = self.disc[k]
            tot: dict[str, float] = defaultdict(float)
            mass: dict[str, float] = defaultdict(float)
            for g, v in kn[k].items():
                h = g[:-1]
                tot[h] += v
                mass[h] += d1 if v == 1 else d2 if v == 2 else d3
            self.hist.append({h: (tot[h], mass[h]) for h in tot})
        self.train_symbols = sum(len(s) - 1 for s in seqs)
        return self

    def _d(self, k: int, c: float) -> float:
        d1, d2, d3 = self.disc[k]
        return 0.0 if c == 0 else d1 if c == 1 else d2 if c == 2 else d3

    def prob(self, context: str, sym: str) -> float:
        """P(sym | context), using the last ``order - 1`` symbols of ``context``."""
        context = context[-(self.order - 1):] if self.order > 1 else ""
        p = 1.0 / self.vocab
        for k in range(1, len(context) + 2):
            h = context[len(context) - (k - 1):] if k > 1 else ""
            st = self.hist[k].get(h)
            if st is None:
                continue  # unseen history: P_k = P_{k-1}
            tot, mass = st
            c = self.counts[k].get(h + sym, 0)
            p = max(c - self._d(k, c), 0.0) / tot + (mass / tot) * p
        return p

    def symbol_bits(self, context: str, sym: str) -> float:
        bits = -math.log2(self.prob(context, sym))
        if self.unit == "char" and sym != CHAR_EOS and sym not in self.charset:
            bits += 8 * len(sym.encode("utf-8"))  # escape (unseen symbol), then its bytes verbatim
        return bits

    def verse_bits(self, text: str) -> float:
        s = encode(text, self.unit)
        return sum(self.symbol_bits(s[max(0, i - self.order + 1):i], s[i]) for i in range(1, len(s)))


def run(data: Path, out: Path, order: int = DEFAULT_ORDER, eval_split: str = "test", lang: str | None = None,
        unit: str = "byte") -> dict:
    t0 = time.time()
    train = load_split(data, "train")
    test = load_split(data, eval_split)
    empty = [i for i, t in zip(test.ids, test.texts) if not t.strip()]
    if empty:
        raise ValueError(f"{len(empty)} empty {eval_split} verses, e.g. {empty[:5]}")
    model = KneserNey(order, unit).fit(train.texts)
    bits = [model.verse_bits(t) for t in test.texts]
    nbytes = [len(t.encode("utf-8")) for t in test.texts]
    nsym = [len(t.encode("utf-8") if unit == "byte" else t) + 1 for t in test.texts]  # + closing EOS
    uniform = [(b + 1) * math.log2(VOCAB) for b in nbytes]  # step 0: untrained byte model, 8.006 bits/byte
    out.mkdir(parents=True, exist_ok=True)
    meta = {
        "model": f"kneser-ney-{unit}-{order}gram",
        "smoothing": "interpolated modified Kneser-Ney (Chen & Goodman 1998), 3 discounts per order",
        "order": order,
        "lang": lang or data.name,
        "data": str(data),
        "eval_split": eval_split,
        "unit": unit,
        "vocab": model.vocab,
        "total_steps": 1,
        "params": sum(len(c) for c in model.counts[1:]),  # stored n-gram types
        "train_tokens": model.train_symbols,
        "train_verses": len(train.texts),
        "test_verses": len(test.texts),
        "test_bytes": sum(nbytes),
        "discounts": {str(k): [round(x, 4) for x in model.disc[k]] for k in range(1, order + 1)},
        "git_sha": _git_sha(),  # the interim analysis checks runs against the prereg-v1 tag
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    with open(out / "curve.jsonl", "w") as f:
        for step, b in ((0, uniform), (1, bits)):
            f.write(json.dumps({
                "step": step,
                "test_bits_total": float(sum(b)),
                "test_bits_per_verse": float(sum(b) / len(b)),
                "test_bits_per_byte": float(sum(b) / max(1, sum(nbytes))),
                "verse_bits": [round(float(x), 3) for x in b],
            }) + "\n")
    with open(out / "verse_bits.tsv", "w") as f:
        f.write("verse_id\tbits\ttokens\tbytes\n")
        for vid, b, ns, nb in zip(test.ids, bits, nsym, nbytes):
            f.write(f"{vid}\t{b:.4f}\t{ns}\t{nb}\n")
    summary = {"lang": meta["lang"], "bits_per_byte": round(sum(bits) / sum(nbytes), 4),
               "bits_per_verse": round(sum(bits) / len(bits), 2), "seconds": round(time.time() - t0, 1)}
    print(json.dumps(summary), flush=True)
    return summary


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", required=True, type=Path, help="language dir with train.txt, <split>.txt, <split>_ids.txt")
    ap.add_argument("--out", required=True, type=Path, help="run dir, e.g. results/bible-ngram/<lang>/byte/seed0")
    ap.add_argument("--order", type=int, default=DEFAULT_ORDER, help="n-gram order (registered: 5)")
    ap.add_argument("--eval-split", default="test", choices=["test", "dev"],
                    help="dev for checks before the prereg-v1 tag; the prereg forbids scoring test books before it")
    ap.add_argument("--unit", default="byte", choices=["byte", "char"],
                    help="byte (registered) or char (exploratory: same context length in characters for every script)")
    ap.add_argument("--lang", default=None)
    args = ap.parse_args(argv)
    run(args.data, args.out, args.order, args.eval_split, args.lang, args.unit)


if __name__ == "__main__":
    main()
