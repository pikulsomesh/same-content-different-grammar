"""Shared settings for the Mac Mini throughput benchmark (brief §10, §19 step 8).

The benchmark measures training-step throughput only, on random token ids, so it
needs no data and no tokenizer. Both frameworks build the same GPT-2 decoder
(LayerNorm, GELU, learned absolute position embeddings, tied embeddings), with a
leading "seed" axis on every weight so that S independent models (S seeds) can be
trained as one batched model ("seed stacking"). With S = 1 it is the plain model.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Size:
    name: str
    n_layer: int
    d_model: int
    n_head: int
    vocab: int
    ctx: int
    batch: int  # sequences per step, per seed

    def params(self) -> int:
        """Parameters of one model (one seed), tied embeddings counted once."""
        d, L = self.d_model, self.n_layer
        emb = self.vocab * d + self.ctx * d
        block = (
            2 * 2 * d  # two LayerNorms
            + d * 3 * d + 3 * d  # qkv
            + d * d + d  # attention out
            + d * 4 * d + 4 * d  # mlp in
            + 4 * d * d + d  # mlp out
        )
        return emb + L * block + 2 * d  # final LayerNorm

    def flops_per_token(self) -> float:
        """Training FLOPs per token: 6N plus the attention term (nanoGPT / PaLM estimate)."""
        n_non_emb = self.params() - self.vocab * self.d_model - self.ctx * self.d_model
        # the tied output projection still costs 2*V*d per token forward
        n_matmul = n_non_emb + self.vocab * self.d_model
        return 6 * n_matmul + 12 * self.n_layer * self.d_model * self.ctx

    def as_dict(self) -> dict:
        return asdict(self) | {"params_per_seed": self.params()}


# Sizes from brief §10. Context length and batch are not fixed by the brief yet;
# these are reasonable defaults and can be overridden on the command line.
SIZES = {
    # Bible arm, ~1-3M parameters, BPE vocabulary 4,096
    "bible": Size("bible", n_layer=4, d_model=192, n_head=4, vocab=4096, ctx=256, batch=32),
    # Main UN / synthetic arm, ~10M parameters (8 layers, width 320), vocabulary 8,192
    "main": Size("main", n_layer=8, d_model=320, n_head=5, vocab=8192, ctx=512, batch=16),
    # Byte-level control at main size (256 symbols); longer sequences for the same content
    "bytes": Size("bytes", n_layer=8, d_model=320, n_head=5, vocab=256, ctx=1024, batch=8),
    # Scale check, ~30M parameters
    "scale30": Size("scale30", n_layer=10, d_model=512, n_head=8, vocab=8192, ctx=512, batch=16),
    # Tiny size for CI smoke tests only
    "smoke": Size("smoke", n_layer=2, d_model=64, n_head=2, vocab=512, ctx=64, batch=4),
}

LR = 3e-4
WEIGHT_DECAY = 0.1
BETAS = (0.9, 0.95)
GRAD_CLIP = 1.0
