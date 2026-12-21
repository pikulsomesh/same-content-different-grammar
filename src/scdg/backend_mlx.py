"""MLX training backend: length-grouped, compiled train step (``mx.compile``), per-verse evaluation,
checkpoints."""

from __future__ import annotations

import json
import os
from functools import partial
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import numpy as np
from mlx.utils import tree_flatten, tree_map, tree_unflatten

from .config import RunConfig
from .grouping import length_groups, row_lengths
from .model_mlx import build_model, dropout_masks

# Row counts a compiled group may have: with padded lengths on a fixed grid this bounds how many
# shapes ``mx.compile`` traces (it retraces for every new input shape and keeps them all).
_POW2 = tuple(2**k for k in range(12))


def _ce(logits, targets):
    """Per-position cross-entropy, ``logsumexp(logits) - logits[target]`` (what torch computes).

    ``nn.losses.cross_entropy`` in recent MLX also builds an index grid, a ``where`` and a second
    logsumexp over the vocabulary ("softmax collapse" fix), several extra (B, T, V) arrays: about
    twice the memory of the output layer for the same value to float rounding."""
    picked = mx.take_along_axis(logits, mx.expand_dims(targets, -1), axis=-1).squeeze(-1)
    return mx.logsumexp(logits, axis=-1) - picked


def _decay(path: str, _w) -> bool:
    # nanoGPT convention: weight-decay matrices and embeddings, not biases or LayerNorm gains
    return path.endswith("weight") and ".ln_" not in path and not path.startswith("ln_")


class MLXTrainer:
    """MLX trainer.

    ``train_step`` runs each batch as length-grouped micro-batches and accumulates their gradients
    (``SCDG_GROUPED=0`` turns this off), as ``backend_torch`` does: a padded position never
    influences a real one, so this is the padded batch's loss and gradient without the padded work.
    Dropout masks are drawn for the whole padded batch in ``nn.Dropout``'s order and sliced per
    group, so a run consumes the same random stream and applies the same masks either way.

    The forward/backward and the optimizer update are compiled separately (``SCDG_MLX_COMPILE=0``
    runs them eagerly). Compiled groups have row counts that are powers of two and lengths on the
    ``length_bucket`` grid, which bounds the number of shapes traced. ``SCDG_MLX_CACHE_GB`` caps
    MLX's buffer cache (freed memory it keeps for reuse; by default up to the memory limit), which
    is what lets several processes share the GPU. ``SCDG_GROUP_OVERHEAD`` sets the per-group cost.
    """

    name = "mlx"
    group_overhead = 1.0e6  # fixed cost per micro-batch, in length_groups' cost units

    def __init__(self, cfg: RunConfig, seed: int, total_steps: int):
        mx.random.seed(seed)
        self.cfg = cfg
        self.grouped = os.environ.get("SCDG_GROUPED", "1") != "0"
        self.compiled = os.environ.get("SCDG_MLX_COMPILE", "1") != "0"
        self.group_overhead = float(os.environ.get("SCDG_GROUP_OVERHEAD", self.group_overhead))
        cache_gb = os.environ.get("SCDG_MLX_CACHE_GB")
        if cache_gb:
            mx.set_cache_limit(int(float(cache_gb) * 2**30))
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

    @property
    def step_impl(self) -> str:
        return ("length-grouped" if self.grouped else "padded") + ("" if self.compiled else ", eager")

    def _compile(self) -> None:
        """Build the train and eval functions. Compiled, they capture the current model and optimizer
        state objects, so this must run again whenever one of them is replaced (``load``)."""
        model, opt, clip = self.model, self.opt, self.cfg.train.grad_clip

        def loss_fn(x, y, m, keep, total):
            return (_ce(model(x, keep), y) * m).sum() / total

        loss_and_grad = nn.value_and_grad(model, loss_fn)

        def update(grads):
            grads, _ = optim.clip_grad_norm(grads, clip)
            opt.update(model, grads)

        def nats(x, y, m):
            return (_ce(model(x), y) * m).sum(axis=1)

        if self.compiled:
            # params (and optimizer state) are inputs, not baked-in constants
            # outputs too: nn.value_and_grad swaps the traced parameters into the model while it runs
            loss_and_grad = mx.compile(loss_and_grad, inputs=[model.state], outputs=[model.state])
            update = mx.compile(update, inputs=[model.state, opt.state], outputs=[model.state, opt.state])
            nats = mx.compile(nats, inputs=[model.state])
        self._grad, self._update, self._nats = loss_and_grad, update, nats

    def num_params(self) -> int:
        return self.model.num_params()

    def _groups(self, batch):
        """(rows, padded length) per micro-batch; one group of every row at full length if not grouped."""
        B, T = batch.inputs.shape
        if not self.grouped:
            return [(np.arange(B), T)]
        if self.compiled:  # bounded set of shapes: power-of-two row counts, lengths on the bucket grid
            align, sizes = self.cfg.train.length_bucket, _POW2
        else:
            align, sizes = 8, None
        groups = length_groups(row_lengths(batch.mask), self.cfg.model.n_embd, self.group_overhead, align, sizes)
        return [(rows, min(t, T)) for rows, t in groups]

    def train_step(self, batch) -> float:
        self.model.train()
        B, T = batch.inputs.shape
        keep = dropout_masks(self.model, B, T)  # same draws as the ungrouped forward
        total = mx.array(float(batch.mask.sum()))
        loss, grads = 0.0, None
        for rows, t in self._groups(batch):
            r = mx.array(rows.astype(np.int32))
            ks = [] if keep is None else [k[r, :t] for k in keep]
            x, y, m = (mx.array(a[rows, :t]) for a in (batch.inputs, batch.targets, batch.mask))
            part, g = self._grad(x, y, m, ks, total)
            loss = loss + part
            grads = g if grads is None else tree_map(mx.add, grads, g)
            mx.async_eval(loss, grads)  # one group's activations alive at a time
        self._update(grads)
        mx.eval(loss, self.model.state, self.opt.state)
        return loss.item()

    def doc_nats(self, batch) -> np.ndarray:
        self.model.eval()
        out = np.zeros(batch.inputs.shape[0], dtype=np.float64)
        for rows, t in self._groups(batch):
            x, y, m = (mx.array(a[rows, :t]) for a in (batch.inputs, batch.targets, batch.mask))
            out[rows] = np.array(self._nats(x, y, m), dtype=np.float64)
        return out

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
