"""nanoGPT-style GPT-2 in MLX (Apple's array framework).

GPT-2 choices kept for comparability with Kallini et al. (2024) and Arzt et al. (2026):
pre-LayerNorm blocks, GELU MLP (4x width), learned absolute position embeddings, input and output
embeddings tied, normal(0, 0.02) init with residual projections scaled by 1/sqrt(2 * n_layer).
"""

from __future__ import annotations

import math

import mlx.core as mx
import mlx.nn as nn

from .config import ModelConfig


def _drop(module: nn.Dropout, x, keep):
    """``module(x)``, or the same dropout with a keep-mask drawn ahead of time by ``dropout_masks``.

    ``nn.Dropout`` computes ``(bernoulli(1 - p) * x) * (1 / (1 - p))``; given the slice of a mask that
    ``dropout_masks`` drew for the whole batch, a forward pass over a subset of rows applies exactly
    the masks the whole batch would have had (see ``backend_mlx``)."""
    if keep is None:
        return module(x)
    return (keep * x) * (1 / module._p_1)


class CausalSelfAttention(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        assert cfg.n_embd % cfg.n_head == 0
        self.n_head = cfg.n_head
        self.c_attn = nn.Linear(cfg.n_embd, 3 * cfg.n_embd, bias=cfg.bias)
        self.c_proj = nn.Linear(cfg.n_embd, cfg.n_embd, bias=cfg.bias)
        self.resid_dropout = nn.Dropout(cfg.dropout)

    def __call__(self, x, keep=None):
        B, T, C = x.shape
        q, k, v = mx.split(self.c_attn(x), 3, axis=-1)
        h, hd = self.n_head, C // self.n_head
        q, k, v = (t.reshape(B, T, h, hd).transpose(0, 2, 1, 3) for t in (q, k, v))
        # "causal": the kernel masks internally, no (T, T) additive mask to build or read
        y = mx.fast.scaled_dot_product_attention(q, k, v, scale=1.0 / math.sqrt(hd), mask="causal")
        y = y.transpose(0, 2, 1, 3).reshape(B, T, C)
        return _drop(self.resid_dropout, self.c_proj(y), keep)


class MLP(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.c_fc = nn.Linear(cfg.n_embd, 4 * cfg.n_embd, bias=cfg.bias)
        self.c_proj = nn.Linear(4 * cfg.n_embd, cfg.n_embd, bias=cfg.bias)
        self.dropout = nn.Dropout(cfg.dropout)

    def __call__(self, x, keep=None):
        # GPT-2 uses the tanh approximation of GELU
        return _drop(self.dropout, self.c_proj(nn.gelu_approx(self.c_fc(x))), keep)


class Block(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.ln_1 = nn.LayerNorm(cfg.n_embd, bias=cfg.bias)
        self.attn = CausalSelfAttention(cfg)
        self.ln_2 = nn.LayerNorm(cfg.n_embd, bias=cfg.bias)
        self.mlp = MLP(cfg)

    def __call__(self, x, keep=(None, None)):
        x = x + self.attn(self.ln_1(x), keep[0])
        return x + self.mlp(self.ln_2(x), keep[1])


class GPT(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        self.wte = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        self.wpe = nn.Embedding(cfg.block_size, cfg.n_embd)
        self.drop = nn.Dropout(cfg.dropout)
        self.h = [Block(cfg) for _ in range(cfg.n_layer)]
        self.ln_f = nn.LayerNorm(cfg.n_embd, bias=cfg.bias)
        self._init_weights()

    def _init_weights(self):
        std = 0.02
        proj_std = 0.02 / math.sqrt(2 * self.cfg.n_layer)

        def init(path, p):
            if path.endswith("bias"):
                return mx.zeros_like(p)
            if path.startswith("ln") or ".ln_" in path:
                return mx.ones_like(p)
            s = proj_std if path.endswith("c_proj.weight") else std
            return mx.random.normal(p.shape) * s

        from mlx.utils import tree_flatten, tree_unflatten

        flat = tree_flatten(self.parameters())
        self.update(tree_unflatten([(k, init(k, v)) for k, v in flat]))

    def __call__(self, idx, keep=None):
        """Logits. ``keep``: optional dropout masks from ``dropout_masks`` (sliced to ``idx``'s shape)."""
        B, T = idx.shape
        keep = keep or [None] * (1 + 2 * len(self.h))
        x = _drop(self.drop, self.wte(idx) + self.wpe.weight[:T], keep[0])
        for i, block in enumerate(self.h):
            x = block(x, keep[1 + 2 * i : 3 + 2 * i])
        x = self.ln_f(x)
        return self.wte.as_linear(x)  # tied output embedding

    def num_params(self, non_embedding: bool = False) -> int:
        from mlx.utils import tree_flatten

        n = sum(v.size for _, v in tree_flatten(self.parameters()))
        if non_embedding:
            n -= self.wpe.weight.size
        return n


# --- Llama-style robustness model (brief §10) -------------------------------------------------
# RMSNorm, SwiGLU, rotary position embeddings, no biases, tied embeddings. Parameter names match
# ``model_torch.Llama`` and reuse the GPT-2 names (ln_*, attn.c_attn, *.c_proj, wte) where the role
# is the same, so ``_init_weights`` and the backend weight-decay rule apply unchanged.


class LlamaAttention(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        assert cfg.n_embd % cfg.n_head == 0 and (cfg.n_embd // cfg.n_head) % 2 == 0
        self.n_head = cfg.n_head
        hd = cfg.n_embd // cfg.n_head
        self.c_attn = nn.Linear(cfg.n_embd, 3 * cfg.n_embd, bias=False)
        self.c_proj = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.rope = nn.RoPE(hd, traditional=False, base=cfg.rope_base)  # rotate-half layout
        self.resid_dropout = nn.Dropout(cfg.dropout)

    def __call__(self, x, keep=None):
        B, T, C = x.shape
        q, k, v = mx.split(self.c_attn(x), 3, axis=-1)
        h, hd = self.n_head, C // self.n_head
        q, k, v = (t.reshape(B, T, h, hd).transpose(0, 2, 1, 3) for t in (q, k, v))
        q, k = self.rope(q), self.rope(k)
        y = mx.fast.scaled_dot_product_attention(q, k, v, scale=1.0 / math.sqrt(hd), mask="causal")
        y = y.transpose(0, 2, 1, 3).reshape(B, T, C)
        return _drop(self.resid_dropout, self.c_proj(y), keep)


class SwiGLU(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        from .config import llama_ffn_hidden

        hidden = llama_ffn_hidden(cfg)
        self.w_gate = nn.Linear(cfg.n_embd, hidden, bias=False)
        self.w_up = nn.Linear(cfg.n_embd, hidden, bias=False)
        self.c_proj = nn.Linear(hidden, cfg.n_embd, bias=False)
        self.dropout = nn.Dropout(cfg.dropout)

    def __call__(self, x, keep=None):
        return _drop(self.dropout, self.c_proj(nn.silu(self.w_gate(x)) * self.w_up(x)), keep)


class LlamaBlock(nn.Module):
    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.ln_1 = nn.RMSNorm(cfg.n_embd, eps=cfg.norm_eps)
        self.attn = LlamaAttention(cfg)
        self.ln_2 = nn.RMSNorm(cfg.n_embd, eps=cfg.norm_eps)
        self.mlp = SwiGLU(cfg)

    def __call__(self, x, keep=(None, None)):
        x = x + self.attn(self.ln_1(x), keep[0])
        return x + self.mlp(self.ln_2(x), keep[1])


class Llama(nn.Module):
    """Llama-style decoder at the same width, depth, heads and init as ``GPT``; see ``ModelConfig``."""

    def __init__(self, cfg: ModelConfig):
        super().__init__()
        self.cfg = cfg
        self.wte = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        self.drop = nn.Dropout(cfg.dropout)
        self.h = [LlamaBlock(cfg) for _ in range(cfg.n_layer)]
        self.ln_f = nn.RMSNorm(cfg.n_embd, eps=cfg.norm_eps)
        GPT._init_weights(self)

    def __call__(self, idx, keep=None):
        B, T = idx.shape
        keep = keep or [None] * (1 + 2 * len(self.h))
        x = _drop(self.drop, self.wte(idx), keep[0])
        for i, block in enumerate(self.h):
            x = block(x, keep[1 + 2 * i : 3 + 2 * i])
        x = self.ln_f(x)
        return self.wte.as_linear(x)  # tied output embedding

    def num_params(self, non_embedding: bool = False) -> int:
        from mlx.utils import tree_flatten

        # No position table to subtract: RoPE has no parameters.
        return sum(v.size for _, v in tree_flatten(self.parameters()))


def dropout_masks(model: nn.Module, B: int, T: int) -> list | None:
    """The keep-masks a training forward pass over a ``(B, T)`` batch would draw, in the same order and
    from the same RNG stream as ``nn.Dropout``: the embedding dropout, then per block the attention
    output and MLP dropouts. ``None`` when dropout is off (eval mode or p = 0), which draws nothing."""
    p = model.cfg.dropout
    if not model.training or p == 0:
        return None
    C = model.cfg.n_embd
    return [mx.random.bernoulli(1 - p, (B, T, C)) for _ in range(1 + 2 * len(model.h))]


def build_model(cfg: ModelConfig) -> nn.Module:
    """The decoder named by ``cfg.arch``."""
    if cfg.arch == "gpt2":
        return GPT(cfg)
    if cfg.arch == "llama":
        return Llama(cfg)
    raise ValueError(f"unknown arch {cfg.arch!r}")
