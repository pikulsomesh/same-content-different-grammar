"""Whole-text surprisal under a causal language model.

The scorer is any callable ``logits_fn(input_ids, attention_mask) -> logits`` on torch tensors of
shape ``(B, T)`` returning ``(B, T, V)``. Each text is scored as ``[BOS] tokens`` (Goldfish models are
trained with ``[CLS]`` prepended) and the result is the total number of bits needed to predict every
text token (optionally also the end-of-sequence token). Texts longer than the context are scored
with a sliding window: every token is predicted once, with at least ``max_len - stride`` tokens of
left context after the first window (the standard strided-perplexity scheme).

Bits per UTF-8 byte is the comparable unit across tokenizers; bits per token is reported only for
diagnostics.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Callable, Sequence

LN2 = math.log(2.0)


@dataclass
class TextScore:
    n_bytes: int
    n_chars: int
    n_tokens: int
    bits: float

    @property
    def bits_per_byte(self) -> float:
        return self.bits / self.n_bytes if self.n_bytes else float("nan")

    @property
    def bits_per_char(self) -> float:
        return self.bits / self.n_chars if self.n_chars else float("nan")

    @property
    def bits_per_token(self) -> float:
        return self.bits / self.n_tokens if self.n_tokens else float("nan")

    def as_dict(self) -> dict:
        d = asdict(self)
        d.update(bpb=self.bits_per_byte, bpc=self.bits_per_char, bpt=self.bits_per_token)
        return d


def _windows(n: int, max_len: int, stride: int) -> list[tuple[int, int, int]]:
    """Split ``n`` input positions into windows ``(start, end, first_scored)``.

    Positions index the full sequence ``[BOS] t1 .. tk`` (``n = k + 1``); the target at position ``i``
    is the token at ``i + 1``. A window covers inputs ``start:end`` and scores targets for inputs
    ``first_scored:end`` so that every target is scored exactly once.
    """
    if n <= max_len:
        return [(0, n, 0)]
    out = []
    scored_to = 0
    start = 0
    while True:
        end = min(start + max_len, n)
        out.append((start, end, scored_to))
        scored_to = end
        if end == n:
            return out
        start = end - (max_len - stride)


def score_token_ids(
    logits_fn: Callable,
    seqs: Sequence[Sequence[int]],
    *,
    bos_id: int,
    eos_id: int | None = None,
    pad_id: int = 0,
    max_len: int = 512,
    stride: int = 256,
    batch_size: int = 16,
    device: str = "cpu",
) -> list[tuple[float, int]]:
    """Return ``(bits, n_predicted_tokens)`` for each token sequence.

    ``eos_id`` adds the end-of-sequence prediction to each text's cost (off by default).
    """
    import torch

    if not 0 < stride <= max_len - 1:
        raise ValueError("need 0 < stride < max_len")
    # Expand each text into (text index, inputs, targets, first scored offset) windows.
    jobs: list[tuple[int, list[int], list[int], int]] = []
    for i, ids in enumerate(seqs):
        full = [bos_id, *ids] + ([eos_id] if eos_id is not None else [])
        inputs, targets = full[:-1], full[1:]
        if not inputs:
            continue
        for start, end, first in _windows(len(inputs), max_len, stride):
            jobs.append((i, inputs[start:end], targets[start:end], first - start))
    bits = [0.0] * len(seqs)
    counts = [0] * len(seqs)
    # Sort by length so batches pad little; results are accumulated by index so order is irrelevant.
    jobs.sort(key=lambda j: len(j[1]))
    with torch.no_grad():
        for b in range(0, len(jobs), batch_size):
            chunk = jobs[b : b + batch_size]
            T = max(len(j[1]) for j in chunk)
            inp = torch.full((len(chunk), T), pad_id, dtype=torch.long)
            tgt = torch.full((len(chunk), T), -100, dtype=torch.long)
            att = torch.zeros((len(chunk), T), dtype=torch.long)
            for r, (_, x, y, first) in enumerate(chunk):
                inp[r, : len(x)] = torch.tensor(x)
                att[r, : len(x)] = 1
                tgt[r, first : len(y)] = torch.tensor(y[first:])
            logits = logits_fn(inp.to(device), att.to(device)).float()
            logp = torch.log_softmax(logits, dim=-1)
            mask = tgt != -100
            tok_lp = torch.gather(logp, -1, tgt.clamp(min=0).to(logp.device).unsqueeze(-1)).squeeze(-1)
            tok_lp = tok_lp * mask.to(tok_lp.device)
            row_bits = (-tok_lp.sum(-1) / LN2).cpu().tolist()
            row_n = mask.sum(-1).tolist()
            for r, (i, *_rest) in enumerate(chunk):
                bits[i] += row_bits[r]
                counts[i] += int(row_n[r])
    return list(zip(bits, counts))


def score_texts(scorer, texts: Sequence[str], **kw) -> list[TextScore]:
    """Score raw texts with an object exposing ``encode(text) -> ids``, ``bos_id``, ``eos_id``,
    ``pad_id``, ``max_len``, ``device`` and ``logits(input_ids, attention_mask)``.

    Empty texts get ``bits = 0`` and ``n_bytes = 0`` (bits per byte NaN); summaries skip them.
    """
    ids = [scorer.encode(t) if t else [] for t in texts]
    opts = dict(
        bos_id=scorer.bos_id,
        pad_id=scorer.pad_id,
        max_len=scorer.max_len,
        device=scorer.device,
    )
    opts.update(kw)
    res = score_token_ids(scorer.logits, [x if t else [] for x, t in zip(ids, texts)], **opts)
    out = []
    for t, x, (b, n) in zip(texts, ids, res):
        if not t:
            out.append(TextScore(0, 0, 0, 0.0))
        else:
            out.append(TextScore(len(t.encode("utf-8")), len(t), len(x), b))
    return out
