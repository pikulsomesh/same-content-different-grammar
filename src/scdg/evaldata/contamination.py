"""Check that no evaluation text leaked into a training corpus.

Uses word n-grams (default 13, the threshold used in GPT-3-style contamination checks) for
space-delimited scripts and character n-grams (default 50) otherwise, so it also works for
Japanese, Mandarin, Thai, Burmese and Khmer.
"""

from __future__ import annotations

from typing import Iterable

NO_SPACE_SCRIPTS = ("Jpan", "Hans", "Hant", "Thai", "Mymr", "Khmr", "Laoo")


def _grams(text: str, n: int, chars: bool) -> set:
    if chars:
        t = "".join(text.split())
        return {t[i:i + n] for i in range(len(t) - n + 1)}
    w = text.split()
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def overlap(train_lines: Iterable[str], eval_texts: Iterable[str], chars: bool = False,
            n: int | None = None) -> dict:
    """Return how many evaluation texts share at least one n-gram with the training lines."""
    n = n or (50 if chars else 13)
    evals = list(eval_texts)
    index: dict = {}
    for i, t in enumerate(evals):
        for g in _grams(t, n, chars):
            index.setdefault(g, set()).add(i)
    hit: set[int] = set()
    for line in train_lines:
        for g in _grams(line, n, chars):
            if g in index:
                hit |= index[g]
    return {"n_eval": len(evals), "n_contaminated": len(hit), "ids": sorted(hit), "ngram": n,
            "unit": "char" if chars else "word"}
