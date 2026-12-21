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


# ----- graded positive control and parse-noise control (prereg C2/C3, second review) ------------------
def sentence_key(sent: Sentence) -> str:
    """Stable per-sentence key: the word forms, so the choice does not depend on sharding or line numbers."""
    return " ".join(w.form for w in sent.words)


def hash_unit(text: str, salt: str) -> float:
    """Deterministic number in [0, 1) from ``salt`` and ``text``."""
    import hashlib

    return int.from_bytes(hashlib.sha256(f"{salt}\x00{text}".encode()).digest()[:8], "big") / 2**64


def localshuffle_dose(p: float, salt: str = "localshuffle-dose"):
    """Local shuffle applied to a fixed share ``p`` of sentences (chosen by hash of the sentence)."""

    def transform(sent: Sentence) -> Sentence:
        return localshuffle(sent) if hash_unit(sentence_key(sent), salt) < p else sent

    transform.__name__ = f"localshuffle_p{round(p * 100):02d}"
    transform.__doc__ = f"Local shuffle on a hash-chosen {p:.0%} of sentences."
    return transform


localshuffle_p10 = localshuffle_dose(0.10)
localshuffle_p25 = localshuffle_dose(0.25)

# Target: the share of UD EWT dev sentences whose xov output from the Stanza parse differs from the output from
# the gold parse, 1 - 78.5% = 21.5% (parser check run 50716048187, results/counterfactual/ud_parser_check.md).
# Sentences with no head of two non-punctuation dependents cannot be swapped, so the selection rate is set
# higher: 0.25 gives 21.4% of UD EWT dev sentences changed.
PARSE_NOISE_RATE = 0.25
NOISE_STAY = {"punct"}


def parse_noise(rate: float = PARSE_NOISE_RATE, salt: str = "parsenoise"):
    """Swap two sibling constituents in a hash-chosen share ``rate`` of sentences (identity otherwise).

    The head is drawn (hash-seeded) among words with at least two non-punctuation dependents; two of its units
    (dependent subtrees, or the head word itself) swap places. Models the kind of irregularity a parser error
    introduces into a word-order transform, without any systematic order change.
    """
    from .reorder import linearize

    def transform(sent: Sentence) -> Sentence:
        key = sentence_key(sent)
        if hash_unit(key, salt) >= rate:
            return sent
        cm = sent.children_map()
        heads = [h for h in range(1, len(sent) + 1)
                 if sum(sent.word(c).base_rel not in NOISE_STAY for c in cm[h]) >= 2]
        if not heads:
            return sent
        rng = random.Random(f"{salt}|{key}")
        target = rng.choice(heads)
        swap: list[int] = []

        def arrange(s, h, units, cm_):
            if h != target:
                return units
            idx = [i for i, u in enumerate(units) if u[0] == "H" or s.word(u[1]).base_rel not in NOISE_STAY]
            i, j = sorted(rng.sample(idx, 2))
            swap[:] = [i, j]
            out = list(units)
            out[i], out[j] = out[j], out[i]
            return out

        return linearize(sent, arrange)[0]

    transform.__name__ = "parsenoise"
    return transform


parsenoise = parse_noise()
