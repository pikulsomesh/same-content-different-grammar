"""PyTorch fallback backend with the same interface as ``backend_mlx``."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from .config import RunConfig
from .data import lr_at
from .model_torch import build_model, dropout_noise


def length_groups(lengths: np.ndarray, width: int, overhead: float, align: int = 8) -> list[tuple[np.ndarray, int]]:
    """Split a batch's rows into groups of similar length: ``[(row indices, padded length), ...]``.

    Rows are sorted by length and cut into contiguous runs that minimise the estimated cost
    ``sum(rows * T * (12 * width + T)) + overhead * groups`` (per-position matmul plus causal
    attention work, with a fixed cost per forward/backward call); ``T`` is the group's longest row
    rounded up to ``align``. Exact dynamic programme over at most a few dozen rows."""
    order = np.argsort(-lengths, kind="stable")
    L = lengths[order]
    n = len(L)
    Ts = [int(-(-max(int(l), 1) // align) * align) for l in L]
    best = [0.0] + [float("inf")] * n  # best[j]: cheapest split of the j longest rows
    cut = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(j):  # rows i..j-1 form the last group; row i is its longest
            T = Ts[i]
            c = best[i] + (j - i) * T * (12 * width + T) + overhead
            if c < best[j]:
                best[j], cut[j] = c, i
    groups, j = [], n
    while j > 0:
        i = cut[j]
        groups.append((np.sort(order[i:j]), Ts[i]))
        j = i
    return groups[::-1]


class TorchTrainer:
    """PyTorch trainer.

    ``train_step`` runs each batch as length-grouped micro-batches and accumulates their gradients
    (``SCDG_GROUPED=0`` turns this off). A padded position never influences a real one (causal
    attention; every other layer is per position), so this computes the same loss and gradient as
    one forward/backward over the right-padded batch, without the padded work, which is ~60% of
    the batch on Bible data. Dropout masks are drawn for the whole padded batch in the original
    RNG order and sliced per group, so a run consumes the same random stream and applies the same
    masks. What differs is float rounding: matmul shapes and the order gradients are summed in.
    """

    name = "torch"
    group_overhead = 3.0e5  # fixed cost per micro-batch, in length_groups' cost units

    def __init__(self, cfg: RunConfig, seed: int, total_steps: int, device: str | None = None):
        torch.manual_seed(seed)
        torch.set_num_threads(int(os.environ.get("SCDG_THREADS", os.cpu_count() or 1)))
        if device is None:
            device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.device = torch.device(device)
        self.cfg = cfg
        self.grouped = os.environ.get("SCDG_GROUPED", "1") != "0"
        self.model = build_model(cfg.model).to(self.device)
        t = cfg.train
        decay, no_decay = [], []
        for n, p in self.model.named_parameters():
            (decay if p.dim() >= 2 else no_decay).append(p)
        self.opt = torch.optim.AdamW(
            [{"params": decay, "weight_decay": t.weight_decay}, {"params": no_decay, "weight_decay": 0.0}],
            lr=t.lr,
            betas=(t.beta1, t.beta2),
        )
        warmup = max(1, int(t.warmup_frac * total_steps))
        self.sched = torch.optim.lr_scheduler.LambdaLR(
            self.opt, lambda s: lr_at(s, 1.0, warmup, total_steps, t.min_lr_ratio)
        )

    @property
    def step_impl(self) -> str:
        return "length-grouped" if self.grouped else "padded"

    def num_params(self) -> int:
        return self.model.num_params()

    def _tensors(self, batch):
        to = lambda a, dt: torch.from_numpy(a).to(self.device, dt)
        return to(batch.inputs, torch.long), to(batch.targets, torch.long), to(batch.mask, torch.float32)

    def train_step(self, batch) -> float:
        self.model.train()
        x, y, m = self._tensors(batch)
        self.opt.zero_grad(set_to_none=True)
        if self.grouped:
            loss = self._grouped_backward(batch, x, y, m)
        else:
            ce = F.cross_entropy(self.model(x).flatten(0, 1), y.flatten(), reduction="none").view_as(m)
            loss = (ce * m).sum() / m.sum()
            loss.backward()
            loss = loss.item()
        torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.cfg.train.grad_clip)
        self.opt.step()
        self.sched.step()
        return loss

    def _grouped_backward(self, batch, x, y, m) -> float:
        B, T = x.shape
        noise = dropout_noise(self.model, B, T, self.device)  # same draws as the ungrouped forward
        total = m.sum()
        loss_sum = 0.0
        for _, idx, t, xs, ys, ms in self._groups(batch, x, y, m):
            nz = None if noise is None else [z[idx, :t] for z in noise]
            ce = F.cross_entropy(self.model(xs, nz).flatten(0, 1), ys.flatten(), reduction="none").view_as(ms)
            part = (ce * ms).sum() / total
            part.backward()
            loss_sum += part.item()
        return loss_sum

    @torch.no_grad()
    def doc_nats(self, batch) -> np.ndarray:
        self.model.eval()
        x, y, m = self._tensors(batch)
        if not self.grouped:
            ce = F.cross_entropy(self.model(x).flatten(0, 1), y.flatten(), reduction="none").view_as(m)
            return (ce * m).sum(dim=1).cpu().double().numpy()  # MPS has no float64
        out = np.zeros(x.shape[0], dtype=np.float64)
        for rows, _, _, xs, ys, ms in self._groups(batch, x, y, m):
            ce = F.cross_entropy(self.model(xs).flatten(0, 1), ys.flatten(), reduction="none").view_as(ms)
            out[rows] = (ce * ms).sum(dim=1).cpu().double().numpy()
        return out

    def _groups(self, batch, x, y, m):
        """Length groups of the batch's rows: (rows, rows as a tensor, padded length, inputs, targets, mask)."""
        T = x.shape[1]
        has = batch.mask > 0  # a row's last scored position + 1 is its length (masks end at the row's end)
        lengths = np.where(has.any(1), T - np.argmax(has[:, ::-1], axis=1), 0)
        for rows, t in length_groups(lengths, self.cfg.model.n_embd, self.group_overhead):
            t = min(t, T)
            idx = torch.from_numpy(rows).to(self.device)
            yield rows, idx, t, x[idx, :t], y[idx, :t], m[idx, :t]

    def save(self, ckpt_dir: Path, meta: dict) -> None:
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        # RNG state too, so a resumed run draws the same dropout masks as an uninterrupted one
        rng = {"cpu": torch.get_rng_state()}
        if self.device.type == "mps":
            rng["mps"] = torch.mps.get_rng_state()
        torch.save(
            {"model": self.model.state_dict(), "opt": self.opt.state_dict(), "sched": self.sched.state_dict(),
             "rng": rng},
            ckpt_dir / "state.pt",
        )
        (ckpt_dir / "meta.json").write_text(json.dumps(meta))

    def load(self, ckpt_dir: Path) -> dict:
        s = torch.load(ckpt_dir / "state.pt", map_location=self.device)
        self.model.load_state_dict(s["model"])
        self.opt.load_state_dict(s["opt"])
        self.sched.load_state_dict(s["sched"])
        rng = s.get("rng")  # absent in checkpoints written before RNG state was saved
        if rng is not None:
            torch.set_rng_state(rng["cpu"].cpu())
            if "mps" in rng and self.device.type == "mps":
                torch.mps.set_rng_state(rng["mps"].cpu())
        return json.loads((ckpt_dir / "meta.json").read_text())
