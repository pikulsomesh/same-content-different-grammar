"""MLX training backend: compiled train step (``mx.compile``), per-verse evaluation, checkpoints."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import numpy as np
from mlx.utils import tree_flatten, tree_unflatten

from .config import RunConfig
from .model_mlx import build_model


def _decay(path: str, _w) -> bool:
    # nanoGPT convention: weight-decay matrices and embeddings, not biases or LayerNorm gains
    return path.endswith("weight") and ".ln_" not in path and not path.startswith("ln_")


class MLXTrainer:
    name = "mlx"

    def __init__(self, cfg: RunConfig, seed: int, total_steps: int):
        mx.random.seed(seed)
        self.cfg = cfg
        self.model = build_model(cfg.model)
        mx.eval(self.model.parameters())
        t = cfg.train
        warmup = int(t.warmup_frac * total_steps)
        sched = optim.join_schedules(
            [
                optim.linear_schedule(0.0, t.lr, max(1, warmup)),
                optim.cosine_decay(t.lr, max(1, total_steps - warmup), t.lr * t.min_lr_ratio),
            ],
            [max(1, warmup)],
        )
        # bias_correction=True: MLX's Adam defaults to no bias correction, unlike torch.optim.AdamW;
        # without it the two backends take different steps early in training (tests/test_reference.py)
        kw = dict(learning_rate=sched, betas=[t.beta1, t.beta2], bias_correction=True)
        self.opt = optim.MultiOptimizer(
            [optim.AdamW(weight_decay=t.weight_decay, **kw), optim.AdamW(weight_decay=0.0, **kw)],
            [_decay],
        )
        self.opt.init(self.model.trainable_parameters())
        self._compile()

    def _compile(self) -> None:
        """Build the compiled train and eval functions. They capture the current model, optimizer
        and RNG state objects, so this must run again whenever one of them is replaced (``load``)."""
        model, opt, clip = self.model, self.opt, self.cfg.train.grad_clip

        def loss_fn(x, y, m):
            ce = nn.losses.cross_entropy(model(x), y, reduction="none")
            return (ce * m).sum() / m.sum()

        loss_and_grad = nn.value_and_grad(model, loss_fn)
        state = [model.state, opt.state, mx.random.state]

        @partial(mx.compile, inputs=state, outputs=state)
        def step(x, y, m):
            loss, grads = loss_and_grad(x, y, m)
            grads, _ = optim.clip_grad_norm(grads, clip)
            opt.update(model, grads)
            return loss

        @partial(mx.compile, inputs=[model.state])  # params are inputs, not baked-in constants
        def nats(x, y, m):
            ce = nn.losses.cross_entropy(model(x), y, reduction="none")
            return (ce * m).sum(axis=1)

        self._step, self._nats, self._state = step, nats, state

    def num_params(self) -> int:
        return self.model.num_params()

    def train_step(self, batch) -> float:
        self.model.train()
        loss = self._step(mx.array(batch.inputs), mx.array(batch.targets), mx.array(batch.mask))
        mx.eval(loss, self._state)
        return loss.item()

    def doc_nats(self, batch) -> np.ndarray:
        self.model.eval()
        out = self._nats(mx.array(batch.inputs), mx.array(batch.targets), mx.array(batch.mask))
        return np.array(out, dtype=np.float64)

    def save(self, ckpt_dir: Path, meta: dict) -> None:
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        self.model.save_weights(str(ckpt_dir / "model.safetensors"))
        mx.save_safetensors(str(ckpt_dir / "optimizer.safetensors"), dict(tree_flatten(self.opt.state)))
        # RNG state too, so a resumed run draws the same dropout masks as an uninterrupted one
        mx.eval(mx.random.state)
        mx.save_safetensors(str(ckpt_dir / "rng.safetensors"), {"key": mx.random.state[0]})
        (ckpt_dir / "meta.json").write_text(json.dumps(meta))

    def load(self, ckpt_dir: Path) -> dict:
        self.model.load_weights(str(ckpt_dir / "model.safetensors"))
        self.opt.state = tree_unflatten(list(mx.load(str(ckpt_dir / "optimizer.safetensors")).items()))
        rng = ckpt_dir / "rng.safetensors"
        if rng.exists():  # absent in checkpoints written before RNG state was saved
            hi, lo = (int(v) for v in mx.load(str(rng))["key"].tolist())
            mx.random.seed((hi << 32) | lo)  # key(seed) is [seed >> 32, seed & 0xffffffff]
        mx.eval(self.model.parameters(), self.opt.state, mx.random.state)
        # the compiled step closed over the replaced optimizer state; rebuild it on the new objects
        self._compile()
        return json.loads((ckpt_dir / "meta.json").read_text())
