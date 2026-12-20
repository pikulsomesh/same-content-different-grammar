"""Tiny reference scorers for tests and smoke runs. Not models of interest."""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable


class ByteUnigramScorer:
    """Add-one smoothed unigram model over UTF-8 bytes; ignores context.

    It gives an upper bound that any trained model should beat, and lets the evaluation pipeline
    run end to end without a trained model.
    """

    def __init__(self, texts: Iterable[str]):
        counts = Counter()
        for t in texts:
            counts.update(t.encode("utf-8"))
        total = sum(counts.values()) + 256
        self.bits = [-math.log2((counts.get(b, 0) + 1) / total) for b in range(256)]

    def surprisal_bits(self, texts, contexts=None):
        return [sum(self.bits[b] for b in t.encode("utf-8")) for t in texts]


def from_file(path: str) -> ByteUnigramScorer:
    """Factory for ``scripts/eval_human_sets.py --scorer scdg.evaldata.baselines:from_file``."""
    with open(path, encoding="utf-8") as f:
        return ByteUnigramScorer(f)
