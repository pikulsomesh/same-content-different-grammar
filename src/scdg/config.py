"""Run configuration. One frozen YAML per arm lives in ``configs/``."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class ModelConfig:
    """GPT-2 decoder: LayerNorm, GELU, learned absolute positions, tied embeddings."""

    vocab_size: int = 4096  # set from the tokenizer at run time
    block_size: int = 1024  # longest sequence (verse + 2 separators) in tokens
    n_layer: int = 4
    n_head: int = 4
    n_embd: int = 192
    dropout: float = 0.0
    bias: bool = True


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


def load_config(path: str | Path | None = None, overrides: dict | None = None) -> RunConfig:
    cfg = RunConfig()
    if path is not None:
        with open(path) as f:
            _merge(cfg, yaml.safe_load(f) or {})
    if overrides:
        _merge(cfg, overrides)
    return cfg
