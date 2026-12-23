"""Train a whole arm on one Colab GPU (T4, L4 or A100), resumable across disconnects.

Run from a clone of the repo inside Colab (see scripts/colab/README.md):

    python scripts/colab/train_arm.py --arm synth --langs @data/bible/selection.csv:lang --tokenizers byte \
        --seeds 0,1,2 --config configs/bible.yaml --data-root data/processed/synth \
        --data-build "bash scripts/launch/build_synth.sh" --state /content/drive/MyDrive/scdg --concurrent 4

* Every run of the arm uses the same device type and precision (--amp, default fp16; recorded in meta.json),
  so an arm is never mixed across hardware (prereg: one recipe per arm).
* Work directories and finished results live under --state (Google Drive), so a disconnected runtime resumes
  each run from its last checkpoint (written every train.checkpoint_minutes) when the script is started again.
* Runs that already have results (in the repo or in --state) are skipped. --push copies finished runs into
  results/<arm>/ and pushes branch results/colab-<arm> (needs GH_TOKEN with contents:write); open its PR by hand
  or ask a Claude thread to.
* --bench N trains one run for N steps on the dev split and prints s/step and peak GPU memory, then exits.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "launch"))
import plan as plan_mod  # noqa: E402


def sh(cmd: str) -> None:
    print("+", cmd, flush=True)
    subprocess.run(cmd, shell=True, check=True, cwd=ROOT)


def gpu_name() -> str:
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                              text=True).stdout.strip() or "none"
    except FileNotFoundError:
        return "none"


def train_one(run: dict, a, state: Path) -> tuple[str, int, float]:
    out = state / run["out"]
    if (out / "verse_bits.tsv").exists():
        return run["out"], 0, 0.0
    work = state / "work" / run["out"]
    cmd = [sys.executable, "-m", "scdg.train", "--config", a.config, "--backend", "torch",
           "--data", str(ROOT / a.data_root / run["lang"]), "--lang", run["lang"], "--tokenizer", run["tokenizer"],
           "--seed", str(run["seed"]), "--out", str(out), "--workdir", str(work)]
    if a.bench:
        cmd += ["--eval-split", "dev", "--max-steps", str(a.bench)]
    env = dict(os.environ, SCDG_AMP="" if a.amp == "fp32" else a.amp, PYTHONPATH=str(ROOT / "src"))
    t0 = time.time()
    log = (state / "logs" / (run["out"].replace("/", "_") + ".log"))
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a") as f:
        rc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    dt = time.time() - t0
    print(f"{'done' if rc == 0 else 'FAILED'} {run['out']} in {dt / 60:.1f} min (log {log})", flush=True)
    if rc == 0 and not a.bench:
        shutil.rmtree(work, ignore_errors=True)  # checkpoints are not kept once a run finished
    return run["out"], rc, dt


def push(a, state: Path, outs: list[str]) -> None:
    done = [o for o in outs if (state / o / "verse_bits.tsv").exists()]
    if not done:
        return
    for o in done:
        dst = ROOT / o
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("meta.json", "curve.jsonl", "verse_bits.tsv"):
            if (state / o / f).exists():
                shutil.copy2(state / o / f, dst / f)
    tok = os.environ["GH_TOKEN"]
    os.environ.setdefault("GIT_EMAIL", "colab@localhost")
    repo = os.environ.get("REPO", "pikulsomesh/same-content-different-grammar")
    br = f"results/colab-{a.arm}"
    sh(f"git checkout -B {br} && git add results/{a.arm} && "
       f"git -c user.name=colab -c user.email=\"$GIT_EMAIL\" commit -qm "
       f"'Results: {len(done)} {a.arm} runs trained on Colab ({gpu_name()})' || true")
    sh(f"git push -f https://x-access-token:{tok}@github.com/{repo}.git {br}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arm", required=True)
    p.add_argument("--langs", required=True)
    p.add_argument("--tokenizers", default="bpe")
    p.add_argument("--seeds", default="0,1,2")
    p.add_argument("--config", required=True)
    p.add_argument("--data-root", required=True)
    p.add_argument("--data-build", default="")
    p.add_argument("--state", default="/content/drive/MyDrive/scdg")
    p.add_argument("--concurrent", type=int, default=2, help="runs sharing the GPU at once")
    p.add_argument("--amp", choices=["fp16", "bf16", "fp32"], default="fp16")
    p.add_argument("--bench", type=int, default=0)
    p.add_argument("--push", action="store_true")
    a = p.parse_args(argv)
    state = Path(a.state)
    print(f"GPU: {gpu_name()}  amp: {a.amp}", flush=True)
    if a.data_build and not (ROOT / a.data_root).exists():
        sh(a.data_build)
    langs = plan_mod.parse_langs(a.langs)
    toks = [t for t in a.tokenizers.split(",") if t]
    seeds = [int(s) for s in a.seeds.split(",") if s]
    runs, skipped = plan_mod.plan(a.arm, langs, toks, seeds, ROOT / "results", False)
    if a.bench:
        runs = runs[:1]
    print(f"{len(runs)} runs to train ({skipped} already in results/)", flush=True)
    rec = state / "colab_runs.jsonl"
    rec.parent.mkdir(parents=True, exist_ok=True)
    outs = []
    with ThreadPoolExecutor(max_workers=max(1, a.concurrent)) as ex:
        for out, rc, dt in ex.map(lambda r: train_one(r, a, state), runs):
            outs.append(out)
            with open(rec, "a") as f:
                f.write(json.dumps({"out": out, "rc": rc, "minutes": round(dt / 60, 2), "gpu": gpu_name(),
                                    "amp": a.amp, "bench": a.bench}) + "\n")
            if a.push and len(outs) % 10 == 0:
                push(a, state, outs)
    if a.push:
        push(a, state, outs)


if __name__ == "__main__":
    main()
