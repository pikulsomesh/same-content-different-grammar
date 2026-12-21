"""Stage trained runs into Hugging Face repository layouts (no network access here).

A *run directory* is what ``python -m scdg.train --out <dir>`` writes: ``meta.json``,
``curve.jsonl``, ``verse_bits.tsv`` and ``_work/`` (tokenizer, and the checkpoint when the run used
``--keep-checkpoint``). Runs are found by their ``meta.json`` under
``<runs_root>/<arm>/<lang>/<tokenizer>/seed<k>/``.

Layout produced (one model repository per arm x language, one dataset repository for all metrics)::

    <staging>/models/scdg-<arm>-<lang>/README.md
    <staging>/models/scdg-<arm>-<lang>/<tokenizer>-seed<k>/{model.safetensors,config.json,tokenizer.json,meta.json,curve.jsonl,verse_bits.tsv}
    <staging>/datasets/scdg-results/README.md
    <staging>/datasets/scdg-results/runs/<arm>/<lang>/<tokenizer>/seed<k>/{meta.json,curve.jsonl,verse_bits.tsv}
    <staging>/datasets/scdg-results/runs.csv
    <staging>/plan.json      # what would be uploaded, with the license decision for every run
"""

from __future__ import annotations

import csv
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import cards
from .licenses import run_license

METRIC_FILES = ("meta.json", "curve.jsonl", "verse_bits.tsv")
WEIGHTS_FILE = "model.safetensors"
REPO_PREFIX = "scdg"
RESULTS_REPO = f"{REPO_PREFIX}-results"


@dataclass
class Run:
    arm: str
    lang: str
    tokenizer: str
    seed: int
    path: Path
    meta: dict = field(repr=False, default_factory=dict)

    @property
    def tag(self) -> str:
        return f"{self.tokenizer}-seed{self.seed}"

    @property
    def model_repo(self) -> str:
        return f"{REPO_PREFIX}-{self.arm}-{self.lang}"


def find_runs(runs_root: str | Path, arms: list[str] | None = None) -> list[Run]:
    root = Path(runs_root)
    runs = []
    for meta_path in sorted(root.glob("*/*/*/seed*/meta.json")):
        d = meta_path.parent
        arm, lang, tok = d.parts[-4], d.parts[-3], d.parts[-2]
        if arms and arm not in arms:
            continue
        meta = json.loads(meta_path.read_text())
        runs.append(Run(arm, lang, tok, int(d.name.removeprefix("seed")), d, meta))
    return runs


def _checkpoint_dir(run: Run, weights_root: Path | None) -> Path | None:
    cands = [run.path / "_work" / "checkpoint"]
    if weights_root is not None:
        cands.insert(0, weights_root / run.arm / run.lang / run.tokenizer / f"seed{run.seed}")
    for c in cands:
        if (c / "state.pt").exists() or (c / WEIGHTS_FILE).exists():
            return c
    return None


def export_weights(ckpt: Path, dest: Path) -> str:
    """Write model weights only (no optimizer state) as safetensors. Returns the framework."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if (ckpt / WEIGHTS_FILE).exists():  # MLX checkpoint, or a slim export (see ``slim``)
        shutil.copyfile(ckpt / WEIGHTS_FILE, dest)
        fw = ckpt / "framework.txt"
        return fw.read_text().strip() if fw.exists() else "mlx"
    import torch
    from safetensors.torch import save_file

    state = torch.load(ckpt / "state.pt", map_location="cpu", weights_only=True)["model"]
    save_file({k: v.detach().contiguous().clone() for k, v in state.items()}, str(dest))
    return "torch"


def _model_config(run: Run, framework: str) -> dict:
    cfg = run.meta.get("config", {})
    return {
        "architecture": "scdg-gpt2",
        "framework": framework,
        "model": {**cfg.get("model", {}), "vocab_size": run.meta.get("vocab_size")},
        "tokenizer": run.meta.get("tokenizer"),
        "language": run.lang,
        "arm": run.arm,
        "seed": run.seed,
        "params": run.meta.get("params"),
        "code_version": run.meta.get("code_version"),
        "git_sha": run.meta.get("git_sha"),
    }


def stage(
    runs_root: str | Path,
    staging: str | Path,
    *,
    bible_audit: dict[str, dict] | None = None,
    arms: list[str] | None = None,
    weights_root: str | Path | None = None,
    require_weights: bool = False,
) -> dict:
    """Build the upload tree and a plan. Weights are staged only where the license allows."""
    staging = Path(staging)
    if staging.exists():
        shutil.rmtree(staging)
    wroot = Path(weights_root) if weights_root else None
    runs = find_runs(runs_root, arms)
    plan = {"models": {}, "datasets": {RESULTS_REPO: {"files": 0, "bytes": 0}}, "runs": [], "problems": []}
    by_repo: dict[str, list[tuple[Run, dict]]] = {}
    ds = staging / "datasets" / RESULTS_REPO

    for run in runs:
        lic = run_license(run.arm, run.lang, bible_audit)
        entry = {"arm": run.arm, "lang": run.lang, "tokenizer": run.tokenizer, "seed": run.seed, **lic,
                 "weights_staged": False}
        # metrics go to the results dataset for every run
        mdir = ds / "runs" / run.arm / run.lang / run.tokenizer / f"seed{run.seed}"
        mdir.mkdir(parents=True, exist_ok=True)
        for f in METRIC_FILES:
            if (run.path / f).exists():
                shutil.copyfile(run.path / f, mdir / f)
        if lic["release"] == "weights+metrics":
            ckpt = _checkpoint_dir(run, wroot)
            if ckpt is None:
                msg = f"{run.arm}/{run.lang}/{run.tag}: license allows weights but no checkpoint was kept"
                plan["problems"].append(msg)
                if require_weights:
                    raise FileNotFoundError(msg)
            else:
                rdir = staging / "models" / run.model_repo / run.tag
                fw = export_weights(ckpt, rdir / WEIGHTS_FILE)
                (rdir / "config.json").write_text(json.dumps(_model_config(run, fw), indent=1))
                for tok in (ckpt / "tokenizer.json", run.path / "_work" / "tokenizer.json"):
                    if tok.exists():
                        shutil.copyfile(tok, rdir / "tokenizer.json")
                        break
                for f in METRIC_FILES:
                    if (run.path / f).exists():
                        shutil.copyfile(run.path / f, rdir / f)
                entry["weights_staged"] = True
                by_repo.setdefault(run.model_repo, []).append((run, lic))
        plan["runs"].append(entry)

    for repo, items in by_repo.items():
        run0, lic0 = items[0]
        rdir = staging / "models" / repo
        (rdir / "README.md").write_text(cards.model_card(run0.arm, run0.lang, [r for r, _ in items], lic0))
        files = [p for p in rdir.rglob("*") if p.is_file()]
        plan["models"][repo] = {"license": lic0["weights_license"], "files": len(files),
                                "bytes": sum(p.stat().st_size for p in files)}

    if runs:
        with open(ds / "runs.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(plan["runs"][0]))
            w.writeheader()
            w.writerows(plan["runs"])
        (ds / "README.md").write_text(cards.results_card(plan["runs"]))
        files = [p for p in ds.rglob("*") if p.is_file()]
        plan["datasets"][RESULTS_REPO] = {"license": "cc-by-4.0", "files": len(files),
                                         "bytes": sum(p.stat().st_size for p in files)}
    staging.mkdir(parents=True, exist_ok=True)
    (staging / "plan.json").write_text(json.dumps(plan, indent=1))
    return plan


def slim(workdir: str | Path, dest: str | Path) -> Path:
    """Keep what a release needs from a training workdir: weights (no optimizer) and the tokenizer.

    For CI jobs: ``python -m scdg.release.export --workdir $RUNNER_TEMP/work --out <dir>`` after a run
    with ``--keep-checkpoint``. About a third of the size of the full checkpoint.
    """
    workdir, dest = Path(workdir), Path(dest)
    ckpt = workdir / "checkpoint"
    if not ((ckpt / "state.pt").exists() or (ckpt / WEIGHTS_FILE).exists()):
        raise FileNotFoundError(f"no checkpoint in {ckpt}; train with --keep-checkpoint")
    dest.mkdir(parents=True, exist_ok=True)
    fw = export_weights(ckpt, dest / WEIGHTS_FILE)
    (dest / "framework.txt").write_text(fw + "\n")
    if (workdir / "tokenizer.json").exists():
        shutil.copyfile(workdir / "tokenizer.json", dest / "tokenizer.json")
    return dest


def load_released(run_dir: str | Path):
    """Load a released checkpoint (``<repo>/<tokenizer>-seed<k>/``) as a PyTorch model (GPT-2 or Llama-style, per its config)."""
    import torch
    from safetensors.torch import load_file

    from ..config import ModelConfig
    from ..model_torch import build_model

    d = Path(run_dir)
    cfg = json.loads((d / "config.json").read_text())
    known = ModelConfig.__dataclass_fields__
    mcfg = ModelConfig(**{k: v for k, v in cfg["model"].items() if k in known})
    model = build_model(mcfg)
    state = load_file(str(d / WEIGHTS_FILE))
    if cfg.get("framework") == "mlx":
        state = {k: torch.as_tensor(v) for k, v in state.items()}
    model.load_state_dict(state)
    model.eval()
    return model


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Write weights-only safetensors + tokenizer from a run workdir")
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    print(slim(a.workdir, a.out))
