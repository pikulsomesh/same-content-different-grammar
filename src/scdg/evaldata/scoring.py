"""Framework-free evaluation of a language model on the human-written sets.

A *scorer* is any object with

    surprisal_bits(texts: Sequence[str], contexts: Sequence[str] | None = None) -> list[float]

returning, for each text, the total number of bits the model needs to encode it (its negative
log2-probability), optionally conditioned on a context string. Totals in bits are comparable
across languages, tokenizers and scripts; per-token perplexity is not, and is never reported here.
:class:`CausalLMScorer` adapts any next-token model to this interface.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Callable, Protocol, Sequence

LN2 = math.log(2)


class Scorer(Protocol):
    def surprisal_bits(self, texts: Sequence[str], contexts: Sequence[str] | None = None) -> list[float]: ...


class CausalLMScorer:
    """Adapter for a causal language model.

    ``encode(text) -> list[int]`` is the model's tokenizer (no special tokens).
    ``token_logprobs(ids) -> list[float]`` returns natural-log probabilities of ``ids[1:]`` given
    the preceding ids (length ``len(ids) - 1``). ``bos_id`` is prepended so the first token of a
    text is scored too. Context and text are tokenised separately and concatenated, so the
    scored tokens are exactly the text's own tokens. Inputs longer than ``max_len`` keep the
    rightmost ``max_len`` tokens of context; a text longer than the window is scored in
    consecutive windows that each restart from ``bos_id`` (reported in ``truncated``).
    """

    def __init__(self, encode: Callable[[str], list[int]], token_logprobs: Callable[[list[int]], list[float]],
                 bos_id: int, max_len: int | None = None):
        self.encode, self.token_logprobs, self.bos_id, self.max_len = encode, token_logprobs, bos_id, max_len
        self.truncated = 0

    def _one(self, text: str, context: str | None) -> float:
        ctx = self.encode(context) if context else []
        tgt = self.encode(text)
        if not tgt:
            return 0.0
        L = self.max_len
        if L is None or 1 + len(ctx) + len(tgt) <= L:
            ids = [self.bos_id] + ctx + tgt
            lps = self.token_logprobs(ids)
            return -sum(lps[len(ctx):]) / LN2
        self.truncated += 1
        room = L - 1 - min(len(tgt), L - 1)
        ids = [self.bos_id] + (ctx[-room:] if room else []) + tgt[: L - 1 - room]
        total = -sum(self.token_logprobs(ids)[room:])
        pos = L - 1 - room
        while pos < len(tgt):
            chunk = tgt[pos: pos + L - 1]
            total -= sum(self.token_logprobs([self.bos_id] + chunk))
            pos += len(chunk)
        return total / LN2

    def surprisal_bits(self, texts, contexts=None):
        contexts = contexts or [None] * len(texts)
        return [self._one(t, c) for t, c in zip(texts, contexts)]


def _nbytes(s: str) -> int:
    return len(s.encode("utf-8"))


def parallel_surprisal(scorer: Scorer, items: Sequence[dict], text_key: str = "text") -> dict:
    """Total and mean bits over aligned items (FLORES+ devtest, MASSIVE test).

    ``total_bits`` is the headline: with identical content, a language whose model needs fewer
    bits has learned to predict it better. ``bits_per_byte`` is diagnostic only (byte counts
    differ by script).
    """
    texts = [it[text_key] for it in items]
    bits = scorer.surprisal_bits(texts)
    nbytes = sum(_nbytes(t) for t in texts)
    total = float(sum(bits))
    return {"n": len(items), "total_bits": total, "mean_bits": total / max(len(items), 1),
            "bits_per_byte": total / max(nbytes, 1), "bytes": nbytes,
            "per_item": {str(it["id"]): b for it, b in zip(items, bits)}}


def caption_surprisal(scorer: Scorer, images: Sequence[dict]) -> dict:
    """XM3600: per image, the mean surprisal of its native captions; then summed over images.

    Averaging within an image keeps languages with one caption per image (Bengali, most of Maori)
    on the same footing as those with two.
    """
    flat = [(img["id"], c) for img in images for c in img["captions"]]
    bits = scorer.surprisal_bits([c for _, c in flat])
    per_img: dict[str, list[float]] = defaultdict(list)
    for (k, _), b in zip(flat, bits):
        per_img[k].append(b)
    means = {k: sum(v) / len(v) for k, v in per_img.items()}
    nbytes = sum(_nbytes(c) for _, c in flat)
    return {"n_images": len(means), "n_captions": len(flat), "total_bits": float(sum(means.values())),
            "mean_bits_per_image": float(sum(means.values())) / max(len(means), 1),
            "bits_per_byte": float(sum(bits)) / max(nbytes, 1), "per_item": means}


def multiple_choice(scorer: Scorer, items: Sequence[dict]) -> dict:
    """Belebele, scored zero-shot by likelihood of each answer given passage and question.

    The prompt is language-neutral (passage, newline, question, newline) because the models are
    monolingual. ``acc`` picks the answer with the fewest total bits; ``acc_per_byte`` normalises
    by answer length in UTF-8 bytes. Chance is 0.25. Which one is primary belongs in prereg/.
    """
    texts, ctxs = [], []
    for it in items:
        ctx = f"{it['passage']}\n{it['question']}\n"
        for ch in it["choices"]:
            texts.append(ch)
            ctxs.append(ctx)
    bits = scorer.surprisal_bits(texts, ctxs)
    correct = correct_norm = 0
    for i, it in enumerate(items):
        b = bits[4 * i: 4 * i + 4]
        norm = [x / max(_nbytes(c), 1) for x, c in zip(b, it["choices"])]
        correct += int(min(range(4), key=b.__getitem__) == it["answer"])
        correct_norm += int(min(range(4), key=norm.__getitem__) == it["answer"])
    n = max(len(items), 1)
    return {"n": len(items), "acc": correct / n, "acc_per_byte": correct_norm / n, "chance": 0.25}


def minimal_pairs(scorer: Scorer, pairs: Sequence[dict]) -> dict:
    """MultiBLiMP: share of pairs where the grammatical sentence gets fewer bits. Ties count as wrong."""
    good = scorer.surprisal_bits([p["good"] for p in pairs])
    bad = scorer.surprisal_bits([p["bad"] for p in pairs])
    by: dict[str, list[int]] = defaultdict(list)
    hits = []
    for p, g, b in zip(pairs, good, bad):
        h = int(g < b)
        hits.append(h)
        by[p.get("phenomenon") or "all"].append(h)
    return {"n": len(pairs), "acc": sum(hits) / max(len(hits), 1),
            "by_phenomenon": {k: {"n": len(v), "acc": sum(v) / len(v)} for k, v in sorted(by.items())}}


def nearest_centroid_intent(featurize: Callable[[Sequence[str]], "list[list[float]]"],
                            train: Sequence[dict], test: Sequence[dict]) -> dict:
    """MASSIVE intent accuracy from frozen features (e.g. mean-pooled hidden states).

    A nearest-centroid classifier with cosine similarity: no training hyperparameters, so it is
    identical in every language. Chance is about 1/60.
    """
    import numpy as np

    def unit(x):
        x = np.asarray(x, dtype=np.float64)
        return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)

    Xtr, Xte = unit(featurize([r["text"] for r in train])), unit(featurize([r["text"] for r in test]))
    labels = sorted({r["intent"] for r in train})
    idx = {l: i for i, l in enumerate(labels)}
    y = np.array([idx[r["intent"]] for r in train])
    C = unit(np.stack([Xtr[y == k].mean(0) for k in range(len(labels))]))
    pred = (Xte @ C.T).argmax(1)
    acc = float(np.mean([labels[p] == r["intent"] for p, r in zip(pred, test)]))
    return {"n": len(test), "acc": acc, "n_intents": len(labels)}
