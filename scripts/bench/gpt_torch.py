"""Seed-stacked GPT-2 training step in PyTorch (Metal / MPS backend, CPU fallback).

Same model, initialisation scheme, optimiser and per-seed clipping as gpt_mlx.py.
"""

from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

from common import BETAS, GRAD_CLIP, LR, WEIGHT_DECAY, Size


def pick_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class StackedGPT(nn.Module):
    def __init__(self, cfg: Size, n_seeds: int):
        super().__init__()
        S, d, L, V, T = n_seeds, cfg.d_model, cfg.n_layer, cfg.vocab, cfg.ctx
        self.cfg, self.S = cfg, S
        std, proj_std = 0.02, 0.02 / math.sqrt(2 * L)

        def P(*shape, std=None, fill=None):
            t = torch.empty(*shape)
            if std is not None:
                nn.init.normal_(t, 0.0, std)
            else:
                t.fill_(fill)
            return nn.Parameter(t)

        self.wte = P(S, V, d, std=std)
        self.wpe = P(S, T, d, std=std)
        self.blocks = nn.ModuleList()
        for _ in range(L):
            b = nn.ParameterDict(
                {
                    "ln1_w": P(S, d, fill=1.0), "ln1_b": P(S, d, fill=0.0),
                    "qkv_w": P(S, d, 3 * d, std=std), "qkv_b": P(S, 3 * d, fill=0.0),
                    "out_w": P(S, d, d, std=proj_std), "out_b": P(S, d, fill=0.0),
                    "ln2_w": P(S, d, fill=1.0), "ln2_b": P(S, d, fill=0.0),
                    "fc_w": P(S, d, 4 * d, std=std), "fc_b": P(S, 4 * d, fill=0.0),
                    "proj_w": P(S, 4 * d, d, std=proj_std), "proj_b": P(S, d, fill=0.0),
                }
            )
            self.blocks.append(b)
        self.lnf_w = P(S, d, fill=1.0)
        self.lnf_b = P(S, d, fill=0.0)

    @staticmethod
    def _ln(x, w, b):
        return F.layer_norm(x, (x.shape[-1],)) * w[:, None, :] + b[:, None, :]

    @staticmethod
    def _lin(x, w, b):
        return torch.baddbmm(b[:, None, :], x, w)

    def forward(self, idx):
        S, B, T = idx.shape
        cfg = self.cfg
        d, H = cfg.d_model, cfg.n_head
        hd = d // H
        offs = (torch.arange(S, device=idx.device) * cfg.vocab)[:, None, None]
        tok = F.embedding((idx + offs).reshape(-1), self.wte.reshape(S * cfg.vocab, d))
        x = (tok.reshape(S, B, T, d) + self.wpe[:, None, :T, :]).reshape(S, B * T, d)
        for p in self.blocks:
            h = self._ln(x, p["ln1_w"], p["ln1_b"])
            qkv = self._lin(h, p["qkv_w"], p["qkv_b"]).reshape(S * B, T, 3, H, hd)
            q, k, v = (qkv[:, :, i].transpose(1, 2) for i in range(3))
            a = F.scaled_dot_product_attention(q, k, v, is_causal=True)
            a = a.transpose(1, 2).reshape(S, B * T, d)
            x = x + self._lin(a, p["out_w"], p["out_b"])
            h = self._ln(x, p["ln2_w"], p["ln2_b"])
            h = F.gelu(self._lin(h, p["fc_w"], p["fc_b"]), approximate="tanh")
            x = x + self._lin(h, p["proj_w"], p["proj_b"])
        x = self._ln(x, self.lnf_w, self.lnf_b)
        return torch.bmm(x, self.wte.transpose(1, 2))


def loss_fn(model, x, y):
    logits = model(x)
    S = x.shape[0]
    ce = F.cross_entropy(logits.reshape(-1, logits.shape[-1]), y.reshape(-1), reduction="none")
    return ce.reshape(S, -1).mean(dim=1).sum()


@torch.no_grad()
def clip_per_seed(params, max_norm):
    grads = [p.grad for p in params]
    sq = sum(g.pow(2).sum(dim=tuple(range(1, g.ndim))) for g in grads)
    scale = torch.clamp(max_norm / (sq.sqrt() + 1e-6), max=1.0)
    for g in grads:
        g.mul_(scale.reshape((-1,) + (1,) * (g.ndim - 1)))


def _make_optimizer(params):
    kw = dict(lr=LR, betas=BETAS, weight_decay=WEIGHT_DECAY)
    try:
        return torch.optim.AdamW(params, fused=True, **kw), "fused"
    except (RuntimeError, TypeError, ValueError):
        return torch.optim.AdamW(params, foreach=True, **kw), "foreach"


def build(cfg: Size, n_seeds: int, compile_step: bool, seed: int = 0):
    torch.manual_seed(seed)
    dev = pick_device()
    model = StackedGPT(cfg, n_seeds).to(dev)
    params = list(model.parameters())
    opt, opt_kind = _make_optimizer(params)
    fwd = torch.compile(model) if compile_step else model

    def sync():
        if dev.type == "mps":
            torch.mps.synchronize()

    def run(x, y):
        opt.zero_grad(set_to_none=True)
        loss = loss_fn(fwd, x, y)
        loss.backward()
        clip_per_seed(params, GRAD_CLIP)
        opt.step()
        sync()
        return loss

    def make_batch(i):
        g = torch.Generator().manual_seed(1000 + i)
        data = torch.randint(0, cfg.vocab, (n_seeds, cfg.batch, cfg.ctx + 1), generator=g).to(dev)
        return data[..., :-1].contiguous(), data[..., 1:].contiguous()

    run.optimizer_kind = opt_kind
    return run, make_batch, sync


def device_name() -> str:
    return str(pick_device())


def reset_peak():
    pass


def peak_bytes() -> int:
    if pick_device().type == "mps":
        return int(torch.mps.driver_allocated_memory())
    return -1


def version() -> str:
    return torch.__version__
