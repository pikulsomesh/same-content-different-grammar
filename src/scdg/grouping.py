"""Length-grouped micro-batches, shared by both backends.

A batch right-pads every row to its longest one, so on verse- and sentence-level data most of a
step's work is padding. A padded position never influences a real one (causal attention; every other
layer acts per position), so a step can instead run the rows in groups of similar length, each padded
only to its own longest row, and sum the groups' gradients: the same objective without the padding.
"""

from __future__ import annotations

import numpy as np


def row_lengths(mask: np.ndarray) -> np.ndarray:
    """Each row's length: its last scored position + 1 (masks end at the row's end), 0 if none."""
    has = mask > 0
    T = mask.shape[1]
    return np.where(has.any(1), T - np.argmax(has[:, ::-1], axis=1), 0)


def length_groups(
    lengths: np.ndarray,
    width: int,
    overhead: float,
    align: int = 8,
    sizes: tuple[int, ...] | None = None,
) -> list[tuple[np.ndarray, int]]:
    """Split a batch's rows into groups of similar length: ``[(row indices, padded length), ...]``.

    Rows are sorted by length and cut into contiguous runs that minimise the estimated cost
    ``sum(rows * T * (12 * width + T)) + overhead * groups`` (per-position matmul plus causal
    attention work, with a fixed cost per forward/backward call); ``T`` is the group's longest row
    rounded up to ``align``. ``sizes``, if given, restricts how many rows a group may hold (it must
    contain 1, so every batch can be split); a compiled step sees fewer distinct shapes that way.
    Exact dynamic programme over at most a few dozen rows."""
    order = np.argsort(-lengths, kind="stable")
    L = lengths[order]
    n = len(L)
    if sizes is not None and 1 not in sizes:
        raise ValueError("sizes must contain 1")
    Ts = [int(-(-max(int(l), 1) // align) * align) for l in L]
    best = [0.0] + [float("inf")] * n  # best[j]: cheapest split of the j longest rows
    cut = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(j):  # rows i..j-1 form the last group; row i is its longest
            if sizes is not None and (j - i) not in sizes:
                continue
            T = Ts[i]
            c = best[i] + (j - i) * T * (12 * width + T) + overhead
            if c < best[j]:
                best[j], cut[j] = c, i
    groups, j = [], n
    while j > 0:
        i = cut[j]
        groups.append((np.sort(order[i:j]), Ts[i]))
        j = i
    return groups[::-1]
