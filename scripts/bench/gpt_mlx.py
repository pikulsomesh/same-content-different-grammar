"""Seed-stacked GPT-2 training step in MLX.

Every weight has a leading axis of length S (number of stacked seeds). Seed s sees
its own batch, its own initialisation and its own gradient-norm clip, so the S
models are trained independently even though they share one computation graph.
AdamW is elementwise, so stacking does not couple the optimiser either.
"""

from __future__ import annotations

import math
from functools import partial

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim

from common import BETAS, GRAD_CLIP, LR, WEIGHT_DECAY, Size


def _init(key, shape, std):
    return mx.random.normal(shape, key=key) * std


class StackedGPT(nn.Module):
    def __init__(self, cfg: Size, n_seeds: int, seed: int = 0):
        super().__init__()
        S, d, L, V, T = n_seeds, cfg.d_model, cfg.n_layer, cfg.vocab, cfg.ctx
        self.cfg, self.S = cfg, S
        keys = iter(mx.random.split(mx.random.key(seed), 4 + 4 * L))
        std, proj_std = 0.02, 0.02 / math.sqrt(2 * L)
        self.wte = _init(next(keys), (S, V, d), std)
        self.wpe = _init(next(keys), (S, T, d), std)
        self.blocks = []
        for _ in range(L):
            self.blocks.append(
                {
                    "ln1_w": mx.ones((S, d)), "ln1_b": mx.zeros((S, d)),
                    "qkv_w": _init(next(keys), (S, d, 3 * d), std), "qkv_b": mx.zeros((S, 3 * d)),
                    "out_w": _init(next(keys), (S, d, d), proj_std), "out_b": mx.zeros((S, d)),
                    "ln2_w": mx.ones((S, d)), "ln2_b": mx.zeros((S, d)),
                    "fc_w": _init(next(keys), (S, d, 4 * d), std), "fc_b": mx.zeros((S, 4 * d)),
                    "proj_w": _init(next(keys), (S, 4 * d, d), proj_std), "proj_b": mx.zeros((S, d)),
                }
            )
        self.lnf_w = mx.ones((S, d))
        self.lnf_b = mx.zeros((S, d))

    @staticmethod
    def _ln(x, w, b):
        # x: (S, N, d); w, b: (S, d)
        return mx.fast.layer_norm(x, None, None, 1e-5) * w[:, None, :] + b[:, None, :]

    @staticmethod
    def _lin(x, w, b):
        # batched over seeds: (S, N, din) @ (S, din, dout)
        return x @ w + b[:, None, :]

    def __call__(self, idx):
        # idx: (S, B, T) int32  ->  logits (S, B*T, V)
        S, B, T = idx.shape
        cfg = self.cfg
        d, H = cfg.d_model, cfg.n_head
        hd = d // H
        offs = (mx.arange(S) * cfg.vocab)[:, None, None]
        tok = mx.take(self.wte.reshape(S * cfg.vocab, d), (idx + offs).reshape(-1), axis=0)
        x = tok.reshape(S, B, T, d) + self.wpe[:, None, :T, :]
        x = x.reshape(S, B * T, d)
        for p in self.blocks:
            h = self._ln(x, p["ln1_w"], p["ln1_b"])
            qkv = self._lin(h, p["qkv_w"], p["qkv_b"]).reshape(S * B, T, 3, H, hd)
            q, k, v = (qkv[:, :, i].transpose(0, 2, 1, 3) for i in range(3))
            a = mx.fast.scaled_dot_product_attention(q, k, v, scale=1.0 / math.sqrt(hd), mask="causal")
            a = a.transpose(0, 2, 1, 3).reshape(S, B * T, d)
            x = x + self._lin(a, p["out_w"], p["out_b"])
            h = self._ln(x, p["ln2_w"], p["ln2_b"])
            h = nn.gelu_approx(self._lin(h, p["fc_w"], p["fc_b"]))
            x = x + self._lin(h, p["proj_w"], p["proj_b"])
        x = self._ln(x, self.lnf_w, self.lnf_b)
        return x @ self.wte.transpose(0, 2, 1)  # tied output projection


def loss_fn(model, x, y):
    logits = model(x)  # (S, B*T, V)
    ce = nn.losses.cross_entropy(logits, y.reshape(y.shape[0], -1), reduction="none")
    # sum over seeds of each seed's mean loss: gradients stay independent per seed
    return ce.mean(axis=1).sum()


def clip_per_seed(grads, max_norm):
    flat = [g for _, g in nn.utils.tree_flatten(grads)]
    sq = sum(mx.sum(g * g, axis=tuple(range(1, g.ndim))) for g in flat)  # (S,)
    scale = mx.minimum(1.0, max_norm / (mx.sqrt(sq) + 1e-6))

    def apply(g):
        return g * scale.reshape((-1,) + (1,) * (g.ndim - 1))

    return nn.utils.tree_map(apply, grads)


def build(cfg: Size, n_seeds: int, compile_step: bool, seed: int = 0):
    """Return (step_fn, make_batch, sync) for the benchmark harness."""
    mx.random.seed(seed)
    model = StackedGPT(cfg, n_seeds, seed)
    mx.eval(model.parameters())
    opt = optim.AdamW(learning_rate=LR, betas=list(BETAS), weight_decay=WEIGHT_DECAY)
    loss_and_grad = nn.value_and_grad(model, loss_fn)

    def raw_step(x, y):
        loss, grads = loss_and_grad(model, x, y)
        grads = clip_per_seed(grads, GRAD_CLIP)
        opt.update(model, grads)
        return loss

    state = [model.state, opt.state]
    step = partial(mx.compile, inputs=state, outputs=state)(raw_step) if compile_step else raw_step

    def run(x, y):
        loss = step(x, y)
        mx.eval(loss, state)
        return loss

    def make_batch(i):
        k = mx.random.key(1000 + i)
        data = mx.random.randint(0, cfg.vocab, (n_seeds, cfg.batch, cfg.ctx + 1), key=k).astype(mx.int32)
        mx.eval(data)
        return data[..., :-1], data[..., 1:]

    def sync():
        mx.synchronize() if hasattr(mx, "synchronize") else None

    return run, make_batch, sync


def device_name() -> str:
    return str(mx.default_device())


def reset_peak():
    if hasattr(mx, "reset_peak_memory"):
        mx.reset_peak_memory()


def peak_bytes() -> int:
    return int(mx.get_peak_memory()) if hasattr(mx, "get_peak_memory") else -1


def version() -> str:
    return mx.__version__
