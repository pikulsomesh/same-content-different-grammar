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
from .grouping import length_groups, row_lengths
from .model_torch import build_model, dropout_noise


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
            device = os.environ.get("SCDG_DEVICE") or (
                "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
        self.device = torch.device(device)
        # Mixed precision is opt-in (SCDG_AMP=fp16|bf16, CUDA only) and recorded in meta.json; an arm must
        # use one setting throughout. fp16 works on T4, L4 and A100 alike (bf16 needs Ampere or newer).
        self.amp = os.environ.get("SCDG_AMP", "") if self.device.type == "cuda" else ""
        if self.device.type == "cuda":
            torch.backends.cuda.matmul.allow_tf32 = False  # same fp32 math on T4, L4 and A100
            torch.backends.cudnn.allow_tf32 = False
        self.scaler = torch.amp.GradScaler("cuda", enabled=self.amp == "fp16")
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

    def _autocast(self):
        dt = {"fp16": torch.float16, "bf16": torch.bfloat16}.get(self.amp)
        return torch.autocast("cuda", dtype=dt, enabled=dt is not None)

    def _logits(self, *a):
        with self._autocast():
            return self.model(*a).float()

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
            ce = F.cross_entropy(self._logits(x).flatten(0, 1), y.flatten(), reduction="none").view_as(m)
            loss = (ce * m).sum() / m.sum()
            self.scaler.scale(loss).backward()
            loss = loss.item()
        self.scaler.unscale_(self.opt)
        torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.cfg.train.grad_clip)
        self.scaler.step(self.opt)
        self.scaler.update()
        self.sched.step()
        return loss

    def _grouped_backward(self, batch, x, y, m) -> float:
        B, T = x.shape
        noise = dropout_noise(self.model, B, T, self.device)  # same draws as the ungrouped forward
        total = m.sum()
        loss_sum = 0.0
        for _, idx, t, xs, ys, ms in self._groups(batch, x, y, m):
            nz = None if noise is None else [z[idx, :t] for z in noise]
            ce = F.cross_entropy(self._logits(xs, nz).flatten(0, 1), ys.flatten(), reduction="none").view_as(ms)
            part = (ce * ms).sum() / total
            self.scaler.scale(part).backward()
            loss_sum += part.item()
        return loss_sum

    @torch.no_grad()
    def doc_nats(self, batch) -> np.ndarray:
        self.model.eval()
        x, y, m = self._tensors(batch)
        if not self.grouped:
            ce = F.cross_entropy(self._logits(x).flatten(0, 1), y.flatten(), reduction="none").view_as(m)
            return (ce * m).sum(dim=1).cpu().double().numpy()  # MPS has no float64
        out = np.zeros(x.shape[0], dtype=np.float64)
        for rows, _, _, xs, ys, ms in self._groups(batch, x, y, m):
            ce = F.cross_entropy(self._logits(xs).flatten(0, 1), ys.flatten(), reduction="none").view_as(ms)
            out[rows] = (ce * ms).sum(dim=1).cpu().double().numpy()
        return out

    def _groups(self, batch, x, y, m):
        """Length groups of the batch's rows: (rows, rows as a tensor, padded length, inputs, targets, mask)."""
        T = x.shape[1]
        lengths = row_lengths(batch.mask)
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
        if self.device.type == "cuda":
            rng["cuda"] = torch.cuda.get_rng_state()
        torch.save(
            {"model": self.model.state_dict(), "opt": self.opt.state_dict(), "sched": self.sched.state_dict(),
             "rng": rng, "scaler": self.scaler.state_dict()},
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
            if "cuda" in rng and self.device.type == "cuda":
                torch.cuda.set_rng_state(rng["cuda"].cpu())
        if s.get("scaler") and self.scaler.is_enabled():
            self.scaler.load_state_dict(s["scaler"])
        return json.loads((ckpt_dir / "meta.json").read_text())
