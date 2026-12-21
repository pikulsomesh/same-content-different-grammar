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
from .model_torch import build_model


class TorchTrainer:
    name = "torch"

    def __init__(self, cfg: RunConfig, seed: int, total_steps: int, device: str | None = None):
        torch.manual_seed(seed)
        torch.set_num_threads(int(os.environ.get("SCDG_THREADS", os.cpu_count() or 1)))
        if device is None:
            device = "mps" if torch.backends.mps.is_available() else "cpu"
        self.device = torch.device(device)
        self.cfg = cfg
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

    def num_params(self) -> int:
        return self.model.num_params()

    def _tensors(self, batch):
        to = lambda a, dt: torch.from_numpy(a).to(self.device, dt)
        return to(batch.inputs, torch.long), to(batch.targets, torch.long), to(batch.mask, torch.float32)

    def train_step(self, batch) -> float:
        self.model.train()
        x, y, m = self._tensors(batch)
        ce = F.cross_entropy(self.model(x).flatten(0, 1), y.flatten(), reduction="none").view_as(m)
        loss = (ce * m).sum() / m.sum()
        self.opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.cfg.train.grad_clip)
        self.opt.step()
        self.sched.step()
        return loss.item()

    @torch.no_grad()
    def doc_nats(self, batch) -> np.ndarray:
        self.model.eval()
        x, y, m = self._tensors(batch)
        ce = F.cross_entropy(self.model(x).flatten(0, 1), y.flatten(), reduction="none").view_as(m)
        return (ce * m).sum(dim=1).cpu().double().numpy()  # MPS has no float64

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
