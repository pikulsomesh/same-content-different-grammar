"""PyTorch fallback, identical architecture to ``model_mlx`` (parameter names match for weight transfer)."""

from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

from .config import ModelConfig


def _drop(module: nn.Dropout, x, noise):
    """``module(x)``, or ``x * noise`` with a dropout noise tensor drawn ahead of time.

    PyTorch's CPU dropout is ``x * (bernoulli(1 - p) / (1 - p))``; ``dropout_noise`` draws the same
    tensors in the same RNG order, so a forward pass over a subset of rows that is given slices of them
    applies exactly the masks the whole batch would have had (see ``backend_torch``)."""
    return module(x) if noise is None else x * noise


class CausalSelfAttention(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.n_head = cfg.n_head
        self.c_attn = nn.Linear(cfg.n_embd, 3 * cfg.n_embd, bias=cfg.bias)
        self.c_proj = nn.Linear(cfg.n_embd, cfg.n_embd, bias=cfg.bias)
        self.resid_dropout = nn.Dropout(cfg.dropout)

    def forward(self, x, noise=None):
        B, T, C = x.shape
        q, k, v = self.c_attn(x).split(C, dim=2)
        h = self.n_head
        q, k, v = (t.view(B, T, h, C // h).transpose(1, 2) for t in (q, k, v))
        y = F.scaled_dot_product_attention(
            q, k, v, is_causal=True  # no attention dropout, matching the MLX model
        )
        y = y.transpose(1, 2).contiguous().view(B, T, C)
        return _drop(self.resid_dropout, self.c_proj(y), noise)


class MLP(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.c_fc = nn.Linear(cfg.n_embd, 4 * cfg.n_embd, bias=cfg.bias)
        self.c_proj = nn.Linear(4 * cfg.n_embd, cfg.n_embd, bias=cfg.bias)
        self.dropout = nn.Dropout(cfg.dropout)

    def forward(self, x, noise=None):
        return _drop(self.dropout, self.c_proj(F.gelu(self.c_fc(x), approximate="tanh")), noise)


class Block(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.ln_1 = nn.LayerNorm(cfg.n_embd, bias=cfg.bias)
        self.attn = CausalSelfAttention(cfg)
        self.ln_2 = nn.LayerNorm(cfg.n_embd, bias=cfg.bias)
        self.mlp = MLP(cfg)

    def forward(self, x, noise=(None, None)):
        x = x + self.attn(self.ln_1(x), noise[0])
        return x + self.mlp(self.ln_2(x), noise[1])


class GPT(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        self.wte = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        self.wpe = nn.Embedding(cfg.block_size, cfg.n_embd)
        self.drop = nn.Dropout(cfg.dropout)
        self.h = nn.ModuleList([Block(cfg) for _ in range(cfg.n_layer)])
        self.ln_f = nn.LayerNorm(cfg.n_embd, bias=cfg.bias)
        self.apply(self._init_weights)
        for name, p in self.named_parameters():
            if name.endswith("c_proj.weight"):
                nn.init.normal_(p, mean=0.0, std=0.02 / math.sqrt(2 * cfg.n_layer))

    @staticmethod
    def _init_weights(m):
        if isinstance(m, nn.Linear):
            nn.init.normal_(m.weight, mean=0.0, std=0.02)
            if m.bias is not None:
                nn.init.zeros_(m.bias)
        elif isinstance(m, nn.Embedding):
            nn.init.normal_(m.weight, mean=0.0, std=0.02)

    def forward(self, idx, noise=None):
        """Logits. ``noise``: optional dropout noise from ``dropout_noise`` (sliced to ``idx``'s shape)."""
        B, T = idx.shape
        noise = noise or [None] * (1 + 2 * len(self.h))
        pos = torch.arange(T, device=idx.device)
        x = _drop(self.drop, self.wte(idx) + self.wpe(pos), noise[0])
        for i, block in enumerate(self.h):
            x = block(x, noise[1 + 2 * i : 3 + 2 * i])
        x = self.ln_f(x)
        return F.linear(x, self.wte.weight)  # tied output embedding

    def num_params(self, non_embedding: bool = False) -> int:
        n = sum(p.numel() for p in self.parameters())
        if non_embedding:
            n -= self.wpe.weight.numel()
        return n


# --- Llama-style robustness model (brief §10) -------------------------------------------------
# RMSNorm, SwiGLU, rotary position embeddings, no biases, tied embeddings. Parameter names follow
# the GPT-2 model where a module has the same role (ln_*, attn.c_attn, *.c_proj, wte), so the
# weight-decay rule, the scaled residual init and MLX <-> PyTorch weight transfer work unchanged.


def rope_tables(T: int, head_dim: int, base: float, device=None):
    """cos/sin tables for rotate-half RoPE (GPT-NeoX layout; MLX ``nn.RoPE(traditional=False)``)."""
    half = head_dim // 2
    inv_freq = base ** (-torch.arange(half, dtype=torch.float32, device=device) / half)
    ang = torch.arange(T, dtype=torch.float32, device=device)[:, None] * inv_freq[None, :]
    return ang.cos(), ang.sin()  # (T, half)


def apply_rope(x, cos, sin):
    half = x.shape[-1] // 2
    x1, x2 = x[..., :half], x[..., half:]
    return torch.cat([x1 * cos - x2 * sin, x1 * sin + x2 * cos], dim=-1)


class LlamaAttention(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        assert cfg.n_embd % cfg.n_head == 0 and (cfg.n_embd // cfg.n_head) % 2 == 0
        self.n_head = cfg.n_head
        self.c_attn = nn.Linear(cfg.n_embd, 3 * cfg.n_embd, bias=False)
        self.c_proj = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.resid_dropout = nn.Dropout(cfg.dropout)

    def forward(self, x, cos, sin, noise=None):
        B, T, C = x.shape
        q, k, v = self.c_attn(x).split(C, dim=2)
        h = self.n_head
        q, k, v = (t.view(B, T, h, C // h).transpose(1, 2) for t in (q, k, v))
        q, k = apply_rope(q, cos, sin), apply_rope(k, cos, sin)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        y = y.transpose(1, 2).contiguous().view(B, T, C)
        return _drop(self.resid_dropout, self.c_proj(y), noise)


class SwiGLU(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        from .config import llama_ffn_hidden

        hidden = llama_ffn_hidden(cfg)
        self.w_gate = nn.Linear(cfg.n_embd, hidden, bias=False)
        self.w_up = nn.Linear(cfg.n_embd, hidden, bias=False)
        self.c_proj = nn.Linear(hidden, cfg.n_embd, bias=False)
        self.dropout = nn.Dropout(cfg.dropout)

    def forward(self, x, noise=None):
        return _drop(self.dropout, self.c_proj(F.silu(self.w_gate(x)) * self.w_up(x)), noise)


class LlamaBlock(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.ln_1 = nn.RMSNorm(cfg.n_embd, eps=cfg.norm_eps)
        self.attn = LlamaAttention(cfg)
        self.ln_2 = nn.RMSNorm(cfg.n_embd, eps=cfg.norm_eps)
        self.mlp = SwiGLU(cfg)

    def forward(self, x, cos, sin, noise=(None, None)):
        x = x + self.attn(self.ln_1(x), cos, sin, noise[0])
        return x + self.mlp(self.ln_2(x), noise[1])


class Llama(nn.Module):
    """Llama-style decoder at the same width, depth, heads and init as ``GPT``; see ``ModelConfig``."""

    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        self.wte = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        self.drop = nn.Dropout(cfg.dropout)
        self.h = nn.ModuleList([LlamaBlock(cfg) for _ in range(cfg.n_layer)])
        self.ln_f = nn.RMSNorm(cfg.n_embd, eps=cfg.norm_eps)
        self.apply(GPT._init_weights)
        for name, p in self.named_parameters():
            if name.endswith("c_proj.weight"):
                nn.init.normal_(p, mean=0.0, std=0.02 / math.sqrt(2 * cfg.n_layer))

    def forward(self, idx, noise=None):
        B, T = idx.shape
        noise = noise or [None] * (1 + 2 * len(self.h))
        cos, sin = rope_tables(T, self.cfg.n_embd // self.cfg.n_head, self.cfg.rope_base, idx.device)
        x = _drop(self.drop, self.wte(idx), noise[0])
        for i, block in enumerate(self.h):
            x = block(x, cos, sin, noise[1 + 2 * i : 3 + 2 * i])
        x = self.ln_f(x)
        return F.linear(x, self.wte.weight)  # tied output embedding

    def num_params(self, non_embedding: bool = False) -> int:
        # No position table to subtract: RoPE has no parameters.
        return sum(p.numel() for p in self.parameters())


def dropout_noise(model: nn.Module, B: int, T: int, device=None) -> list | None:
    """The dropout noise tensors a training forward pass over a ``(B, T)`` batch would draw, in the
    same order and from the same RNG stream: the embedding dropout, then per block the attention
    output and MLP dropouts. ``None`` when dropout is off (eval mode or p = 0), which draws nothing."""
    p = model.cfg.dropout
    if not model.training or p == 0:
        return None
    C = model.cfg.n_embd
    # same as ATen's CPU dropout: empty_like(x).bernoulli_(1 - p).div_(1 - p)
    return [torch.empty((B, T, C), device=device).bernoulli_(1 - p).div_(1 - p)
            for _ in range(1 + 2 * len(model.h))]


def build_model(cfg: ModelConfig) -> nn.Module:
    """The decoder named by ``cfg.arch``."""
    if cfg.arch == "gpt2":
        return GPT(cfg)
    if cfg.arch == "llama":
        return Llama(cfg)
    raise ValueError(f"unknown arch {cfg.arch!r}")
