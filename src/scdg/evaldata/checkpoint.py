"""Scorer for a run trained with ``python -m scdg.train`` (either backend).

    python scripts/eval_human_sets.py --lang hin --scorer scdg.evaldata.checkpoint:load_scorer \
        --scorer-arg results/bible/hin/bpe/seed0 --out results/bible/hin/bpe/seed0/human_eval.jsonl

The run directory must hold ``meta.json`` and ``_work/{tokenizer.json,checkpoint/}``; train with
``--keep-checkpoint`` so the final weights are saved. Every text is scored exactly like a Bible verse
during training: ``[EOS] text [EOS]``, counting the text's tokens and the closing EOS. With a context
(Belebele) the sequence is ``[EOS] context text [EOS]`` and only the text and closing EOS count.
If a sequence exceeds the model's block size, the context is cut from the left first, then the text
is scored in consecutive windows.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from ..config import load_config
from ..data import Batch
from ..tokenizers import load_tokenizer

LN2 = math.log(2.0)


class CheckpointScorer:
    def __init__(self, trainer, tok, block_size: int, batch_size: int = 64):
        self.trainer, self.tok, self.T, self.batch_size = trainer, tok, block_size, batch_size
        self.truncated = 0

    def _sequences(self, text: str, context: str | None):
        """Yield (ids, n_scored): ids starts with EOS, and the last n_scored targets are counted."""
        eos = self.tok.eos_id
        tgt = self.tok.encode(text) + [eos]
        ctx = self.tok.encode(context) if context else []
        if 1 + len(ctx) + len(tgt) - 1 <= self.T:
            yield [eos, *ctx, *tgt], len(tgt)
            return
        self.truncated += 1
        room = max(0, self.T - len(tgt))  # context tokens that still fit (inputs are ids[:-1])
        first = tgt[: self.T - room]
        yield [eos, *(ctx[-room:] if room else []), *first], len(first)
        pos = len(first)
        while pos < len(tgt):  # rare: the text alone is longer than the block
            chunk = tgt[pos: pos + self.T]
            yield [eos, *chunk], len(chunk)
            pos += len(chunk)

    def _score(self, seqs: list[tuple[list[int], int]]) -> np.ndarray:
        out = np.zeros(len(seqs))
        order = np.argsort([len(s) for s, _ in seqs], kind="stable")
        for s in range(0, len(order), self.batch_size):
            idx = order[s: s + self.batch_size]
            L = max(len(seqs[i][0]) - 1 for i in idx)
            B = len(idx)
            x = np.zeros((B, L), np.int32)
            y = np.zeros((B, L), np.int32)
            m = np.zeros((B, L), np.float32)
            for r, i in enumerate(idx):
                ids, k = seqs[i]
                n = len(ids) - 1
                x[r, :n], y[r, :n] = ids[:-1], ids[1:]
                m[r, n - k: n] = 1.0
            out[idx] = self.trainer.doc_nats(Batch(x, y, m, 0)) / LN2
        return out

    def surprisal_bits(self, texts, contexts=None):
        contexts = contexts or [None] * len(texts)
        seqs, owner = [], []
        for i, (t, c) in enumerate(zip(texts, contexts)):
            for s in self._sequences(t, c):
                seqs.append(s)
                owner.append(i)
        bits = self._score(seqs) if seqs else np.zeros(0)
        totals = np.zeros(len(texts))
        np.add.at(totals, np.asarray(owner, dtype=np.int64), bits)
        return totals.tolist()


def load_scorer(run_dir: str, workdir: str | None = None) -> CheckpointScorer:
    from ..train import make_trainer

    run_dir = Path(run_dir)
    work = Path(workdir) if workdir else run_dir / "_work"
    meta = json.loads((run_dir / "meta.json").read_text())
    cfg = load_config(None, meta["config"])
    tok = load_tokenizer(work / "tokenizer.json")
    cfg.model.vocab_size = tok.vocab_size
    trainer = make_trainer(cfg, meta.get("seed", 0), max(1, meta.get("total_steps", 1)))
    trainer.load(work / "checkpoint")
    return CheckpointScorer(trainer, tok, cfg.model.block_size, cfg.train.eval_batch_size)
