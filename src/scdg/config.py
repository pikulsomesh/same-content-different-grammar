"""Run configuration. One frozen YAML per arm lives in ``configs/``."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class ModelConfig:
    """Decoder settings.

    ``arch="gpt2"`` (main): LayerNorm, GELU, learned absolute positions, tied embeddings.
    ``arch="llama"`` (robustness, brief §10): RMSNorm, SwiGLU, rotary position embeddings (RoPE),
    no biases, tied embeddings. ``ffn_hidden=0`` sizes the SwiGLU so the Llama-style model has the
    same non-embedding parameter count as the GPT-2 model of the same config (see ``llama_ffn_hidden``).
    """

    arch: str = "gpt2"  # "gpt2" or "llama"

    vocab_size: int = 4096  # set from the tokenizer at run time
    block_size: int = 1024  # longest sequence (verse + 2 separators) in tokens
    # Context for byte-level runs; 0 = use block_size. Byte verses are several times longer than BPE
    # ones, so the byte tokenizer gets its own context (see ``apply_tokenizer_context``).
    byte_block_size: int = 0
    n_layer: int = 4
    n_head: int = 4
    n_embd: int = 192
    dropout: float = 0.0
    bias: bool = True
    # Llama-style only
    ffn_hidden: int = 0  # SwiGLU hidden width; 0 = parameter-matched to GPT-2 (see llama_ffn_hidden)
    rope_base: float = 10000.0
    norm_eps: float = 1e-5

    def __post_init__(self):
        if self.arch not in ARCHS:
            raise ValueError(f"unknown arch {self.arch!r}; expected one of {ARCHS}")


ARCHS = ("gpt2", "llama")


def gpt2_core_params(cfg: ModelConfig) -> int:
    """GPT-2 parameters outside the token and position embeddings (blocks + final LayerNorm)."""
    C, b = cfg.n_embd, int(cfg.bias)
    ln = C * (1 + b)
    per_layer = 12 * C * C + 9 * C * b + 2 * ln  # qkv + out + 4x MLP (+ biases) + two LayerNorms
    return cfg.n_layer * per_layer + ln


def llama_core_params(cfg: ModelConfig, hidden: int) -> int:
    """Llama-style parameters outside the token embedding (blocks + final RMSNorm); RoPE has none."""
    C = cfg.n_embd
    return cfg.n_layer * (4 * C * C + 3 * C * hidden + 2 * C) + C


def llama_ffn_hidden(cfg: ModelConfig) -> int:
    """SwiGLU width that parameter-matches the GPT-2 model of the same config.

    Matching rule: equal parameters outside the embeddings. Both models tie input and output
    embeddings, so the token embedding is identical; GPT-2's learned position table has no
    Llama counterpart (RoPE is parameter-free) and is left out, as in the usual non-embedding
    count (Kaplan et al., 2020). The three SwiGLU matrices (gate, up, down) replace GPT-2's
    two 4x MLP matrices, its biases and its LayerNorm biases, so the width lands near 8/3 x n_embd.
    """
    if cfg.ffn_hidden > 0:
        return cfg.ffn_hidden
    C, L = cfg.n_embd, cfg.n_layer
    target = gpt2_core_params(cfg)
    return max(1, round((target - L * (4 * C * C + 2 * C) - C) / (3 * C * L)))


@dataclass
class TrainConfig:
    epochs: int = 10
    batch_size: int = 32  # in documents (verses), identical for every language
    lr: float = 1e-3
    min_lr_ratio: float = 0.1
    warmup_frac: float = 0.02
    weight_decay: float = 0.1
    beta1: float = 0.9
    beta2: float = 0.95
    grad_clip: float = 1.0
    eval_every_frac: float = 0.05  # evaluate at every 5% of training
    checkpoint_minutes: float = 30.0
    length_bucket: int = 64  # pad batches to a multiple of this (limits recompiles)
    eval_batch_size: int = 64
    # Scale arms only: cut over-long training documents at the context and score over-long eval
    # documents by sliding window (same as --allow-truncation). Bible arms keep False (prereg §3).
    allow_truncation: bool = False


@dataclass
class TokenizerConfig:
    kind: str = "bpe"  # "bpe" or "byte"
    vocab_size: int = 4096  # BPE only, includes special tokens


@dataclass
class RunConfig:
    model: ModelConfig = field(default_factory=ModelConfig)
    train: TrainConfig = field(default_factory=TrainConfig)
    tokenizer: TokenizerConfig = field(default_factory=TokenizerConfig)
    backend: str = "mlx"  # "mlx" or "torch"; one framework for all reported runs of an arm

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def apply_tokenizer_context(cfg: RunConfig) -> RunConfig:
    """Set ``model.block_size`` to the context of the run's tokenizer: ``byte_block_size`` for byte
    runs when it is set. Call before the model is built; the effective value is what the run records."""
    if cfg.tokenizer.kind == "byte" and cfg.model.byte_block_size > 0:
        cfg.model.block_size = cfg.model.byte_block_size
    return cfg


def _merge(dc, values: dict):
    for k, v in values.items():
        if not hasattr(dc, k):
            raise KeyError(f"unknown config key {k!r} for {type(dc).__name__}")
        cur = getattr(dc, k)
        if dataclasses.is_dataclass(cur):
            _merge(cur, v)
        else:
            setattr(dc, k, type(cur)(v) if cur is not None else v)
    return dc


def _read_yaml(path: Path, seen: tuple = ()) -> list[dict]:
    """A config file and the chain of ``base:`` files it extends, base first."""
    path = Path(path).resolve()
    if path in seen:
        raise ValueError(f"config base cycle through {path}")
    with open(path) as f:
        values = yaml.safe_load(f) or {}
    base = values.pop("base", None)
    chain = _read_yaml(path.parent / base, seen + (path,)) if base else []
    return chain + [values]


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> RunConfig:
    """Load a run config. A file may name ``base: <other.yaml>`` (relative to itself) to extend it,
    so a robustness arm inherits every frozen setting of its parent arm and changes only what it lists."""
    cfg = RunConfig()
    if path is not None:
        for values in _read_yaml(Path(path)):
            _merge(cfg, values)
    if overrides:
        _merge(cfg, overrides)
    return cfg
