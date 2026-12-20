"""Verse-level data handling shared by both backends.

Each verse (document) is one training sequence: ``[EOS] verse-tokens [EOS]``. Batches hold a fixed
number of verses for every language, so every language takes the same number of optimizer steps per
epoch and sees the same content per step ("same content, different compute": token-hungry languages
get longer sequences, never more steps).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def read_lines(path: str | Path) -> list[str]:
    with open(path, encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f]


@dataclass
class Split:
    texts: list[str]
    ids: list[str]


def load_split(data_dir: str | Path, name: str) -> Split:
    """Read ``<name>.txt`` (one verse per line) and optional ``<name>_ids.txt``."""
    data_dir = Path(data_dir)
    texts = read_lines(data_dir / f"{name}.txt")
    ids_path = data_dir / f"{name}_ids.txt"
    ids = read_lines(ids_path) if ids_path.exists() else [str(i) for i in range(len(texts))]
    if len(ids) != len(texts):
        raise ValueError(f"{ids_path}: {len(ids)} ids for {len(texts)} lines")
    return Split(texts, ids)


def encode_docs(tok, texts: list[str]) -> list[np.ndarray]:
    if hasattr(tok, "encode_batch"):
        encoded = tok.encode_batch(texts)
    else:
        encoded = [tok.encode(t) for t in texts]
    eos = tok.eos_id
    return [np.asarray([eos, *ids, eos], dtype=np.int32) for ids in encoded]


@dataclass
class Batch:
    inputs: np.ndarray  # (B, T) int32
    targets: np.ndarray  # (B, T) int32
    mask: np.ndarray  # (B, T) float32, 1 where the target is a real token
    n_truncated: int


def make_batch(docs: list[np.ndarray], block_size: int, bucket: int, pad_id: int) -> Batch:
    """Right-pad documents to a common length (a multiple of ``bucket``, at most ``block_size``)."""
    lengths = [min(len(d) - 1, block_size) for d in docs]
    T = min(block_size, max(bucket, int(math.ceil(max(lengths) / bucket) * bucket)))
    B = len(docs)
    inputs = np.full((B, T), pad_id, dtype=np.int32)
    targets = np.full((B, T), pad_id, dtype=np.int32)
    mask = np.zeros((B, T), dtype=np.float32)
    n_trunc = 0
    for i, d in enumerate(docs):
        n = lengths[i]
        n_trunc += int(len(d) - 1 > block_size)
        inputs[i, :n] = d[:n]
        targets[i, :n] = d[1 : n + 1]
        mask[i, :n] = 1.0
    return Batch(inputs, targets, mask, n_trunc)


class EpochBatcher:
    """Deterministic shuffled batches. Batch ``step`` is a pure function of (seed, step), so a run
    resumes exactly from the step number alone."""

    def __init__(self, docs: list[np.ndarray], batch_size: int, seed: int):
        if len(docs) < batch_size:
            raise ValueError(f"{len(docs)} documents is fewer than batch size {batch_size}")
        self.docs = docs
        self.batch_size = batch_size
        self.seed = seed
        self.steps_per_epoch = len(docs) // batch_size  # drop the remainder; reshuffled each epoch
        self._perm_epoch = -1
        self._perm = None

    def indices(self, step: int) -> np.ndarray:
        epoch, k = divmod(step, self.steps_per_epoch)
        if epoch != self._perm_epoch:
            self._perm = np.random.default_rng([self.seed, epoch]).permutation(len(self.docs))
            self._perm_epoch = epoch
        return self._perm[k * self.batch_size : (k + 1) * self.batch_size]

    def get(self, step: int) -> list[np.ndarray]:
        return [self.docs[i] for i in self.indices(step)]


def eval_batches(docs: list[np.ndarray], batch_size: int):
    """Sorted by length to limit padding; yields (original indices, docs)."""
    order = np.argsort([len(d) for d in docs], kind="stable")
    for s in range(0, len(order), batch_size):
        idx = order[s : s + batch_size]
        yield idx, [docs[i] for i in idx]


def lr_at(step: int, base_lr: float, warmup: int, total: int, min_ratio: float) -> float:
    """Linear warmup from 0, then cosine decay to ``base_lr * min_ratio``. Mirrors the MLX schedule."""
    if step < warmup:
        return base_lr * step / max(1, warmup)
    decay = max(1, total - warmup)
    t = min(step - warmup, decay)
    end = base_lr * min_ratio
    return end + (base_lr - end) * 0.5 * (1 + math.cos(math.pi * t / decay))
