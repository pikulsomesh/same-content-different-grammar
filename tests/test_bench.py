"""Throughput benchmark models (scripts/bench): size bookkeeping and seed-stacking independence."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "bench"))

from common import SIZES  # noqa: E402

CFG = SIZES["smoke"]


def _batch(rng, S):
    d = rng.integers(0, CFG.vocab, (S, 2, CFG.ctx + 1))
    return d[..., :-1], d[..., 1:]


def test_mlx_param_count_and_seed_independence():
    mx = pytest.importorskip("mlx.core")
    import mlx.nn as nn
    from mlx.utils import tree_flatten

    import gpt_mlx

    model = gpt_mlx.StackedGPT(CFG, n_seeds=3)
    n = sum(v.size for _, v in tree_flatten(model.parameters()))
    assert n == 3 * CFG.params()

    rng = np.random.default_rng(0)
    x, y = _batch(rng, 3)
    grad_fn = nn.value_and_grad(model, gpt_mlx.loss_fn)
    _, g1 = grad_fn(model, mx.array(x), mx.array(y))
    x2, y2 = x.copy(), y.copy()
    x2[1:], y2[1:] = _batch(rng, 2)  # change seeds 1 and 2's data only
    _, g2 = grad_fn(model, mx.array(x2), mx.array(y2))
    for (k, a), (_, b) in zip(tree_flatten(g1), tree_flatten(g2)):
        np.testing.assert_allclose(np.array(a[0]), np.array(b[0]), rtol=1e-4, atol=1e-6, err_msg=k)
    assert any(not np.allclose(np.array(a[1]), np.array(b[1])) for (_, a), (_, b) in zip(tree_flatten(g1), tree_flatten(g2)))


def test_torch_param_count_and_seed_independence():
    torch = pytest.importorskip("torch")
    import gpt_torch

    model = gpt_torch.StackedGPT(CFG, n_seeds=3)
    assert sum(p.numel() for p in model.parameters()) == 3 * CFG.params()

    rng = np.random.default_rng(0)

    def grads(x, y):
        model.zero_grad()
        gpt_torch.loss_fn(model, torch.from_numpy(x), torch.from_numpy(y)).backward()
        return [p.grad.clone() for p in model.parameters()]

    x, y = _batch(rng, 3)
    g1 = grads(x, y)
    x2, y2 = x.copy(), y.copy()
    x2[1:], y2[1:] = _batch(rng, 2)
    g2 = grads(x2, y2)
    for a, b in zip(g1, g2):
        torch.testing.assert_close(a[0], b[0], rtol=1e-4, atol=1e-6)


def test_main_size_matches_brief():
    # brief §10: ~10M parameters, 8 layers, width 320
    m = SIZES["main"]
    assert (m.n_layer, m.d_model) == (8, 320)
    assert 9e6 < m.params() < 14e6
    assert 1e6 < SIZES["bible"].params() < 3e6
