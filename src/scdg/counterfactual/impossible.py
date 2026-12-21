"""Positive-control orderings for H1b ("impossible language" style, Kallini et al. 2024).

``localshuffle`` permutes the words of every sentence within consecutive, non-overlapping windows
of 3 words. The permutations come from one fixed seed, restarted for every sentence, so a window
in position k of any sentence gets the same permutation as window k of every other sentence of
that length: deterministic, information-preserving (invertible given the sentence length), and
known to cost a language model bits. Kallini et al. shuffle GPT-2 tokens; here the unit is the
parsed word (punctuation included), so the control goes through the same parse-render path as
the H1b identity and SOV variants.
"""

from __future__ import annotations

import random

from .sentence import Sentence

LOCALSHUFFLE_WINDOW = 3
LOCALSHUFFLE_SEED = 20261221


def window_permutations(n: int, window: int = LOCALSHUFFLE_WINDOW, seed: int = LOCALSHUFFLE_SEED) -> list[int]:
    """Order (0-based source positions) of a sentence of ``n`` words after the local shuffle."""
    rng = random.Random(seed)
    order: list[int] = []
    for start in range(0, n, window):
        block = list(range(start, min(n, start + window)))
        rng.shuffle(block)
        order.extend(block)
    return order


def localshuffle(sent: Sentence) -> Sentence:
    """Shuffle words within fixed 3-word windows (same seed for every sentence)."""
    order = [i + 1 for i in window_permutations(len(sent))]
    if order == list(range(1, len(sent) + 1)):
        return sent
    return sent.reordered(order)


def unshuffle(words: list[str], window: int = LOCALSHUFFLE_WINDOW, seed: int = LOCALSHUFFLE_SEED) -> list[str]:
    """Inverse of the local shuffle on a word list (shows the control loses no information)."""
    order = window_permutations(len(words), window, seed)
    out = [""] * len(words)
    for pos, src in enumerate(order):
        out[src] = words[pos]
    return out
