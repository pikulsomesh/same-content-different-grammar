#!/usr/bin/env python3
"""Mac Mini training throughput benchmark: MLX vs PyTorch-MPS (brief §10, §19 step 8).

For each model size it times one training step (forward, backward, per-seed gradient
clipping, AdamW update) under four settings per framework:

  * compiled step or not  (``mx.compile`` for MLX, ``torch.compile`` for PyTorch)
  * 1 seed, or 3 seeds stacked into one batched model ("seed stacking")

and, for the main size, 3 single-seed processes running at the same time on the GPU.
Every configuration runs in its own subprocess, so a crash or out-of-memory error in
one does not stop the rest, and peak memory is measured per configuration.

The question it answers: what is the fastest way to train the 3 seeds of one language
on this machine, and which framework should every reported run use?

Usage (normally through scripts/bench/run.sh):
    python scripts/bench/bench.py                 # full run, ~30-45 minutes
    python scripts/bench/bench.py --quick         # main size only, ~10 minutes
    python scripts/bench/bench.py --smoke         # CI: tiny model, a few steps
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from common import SIZES  # noqa: E402

REPO = HERE.parents[1]
N_SEEDS = 3
# Brief §10: a 10M model on ~200M tokens; the full Mac queue is ~42 days at 1 TFLOP/s.
MAIN_RUN_TOKENS = 200e6
QUEUE_DAYS_AT_1_TFLOPS = 42


# --------------------------------------------------------------------------- worker


def _backend(fw: str):
    if fw == "mlx":
        import gpt_mlx as m
    elif fw == "torch":
        import gpt_torch as m
    else:
        raise ValueError(fw)
    return m


class _ScdgAdapter:
    """Times the repository's own trainer (src/scdg, one seed, its own compile setting).

    ``lengths="sentences"`` feeds it what training really sees: one sentence per row, right-padded to
    the batch's longest row (rounded up to 64), lengths log-normal around 40 tokens (Bible verses,
    UN sentences and subtitle lines are all near that; a few long rows per batch). Tokens/s then
    counts scored tokens only, so padding work is not counted as throughput."""

    def __init__(self, backend: str, lengths: str = "full"):
        self.backend = backend
        self.lengths = lengths
        self.tokens_per_step = None  # real (scored) tokens per step when batches are padded

    def build(self, size, S, compile_step, seed=0):
        import numpy as np

        sys.path.insert(0, str(REPO / "src"))
        from scdg.config import load_config
        from scdg.data import Batch, make_batch as pad_batch
        from scdg.train import make_trainer

        assert S == 1, "the repository trainer trains one seed per process"
        cfg = load_config(overrides={
            "backend": self.backend,
            "model": {"vocab_size": size.vocab, "block_size": size.ctx, "n_layer": size.n_layer,
                      "n_head": size.n_head, "n_embd": size.d_model, "dropout": 0.0},
            "train": {"batch_size": size.batch},
        })
        tr = make_trainer(cfg, seed, total_steps=10**6)
        self._tr = tr
        rng = np.random.default_rng(seed)

        def make_batch(i):
            if self.lengths == "sentences":
                lens = np.clip(rng.lognormal(np.log(40), 0.6, size.batch).astype(int), 3, size.ctx + 1)
                docs = [rng.integers(1, size.vocab, n).astype(np.int32) for n in lens]
                b = pad_batch(docs, size.ctx, 64, pad_id=0)
                made.append(float(b.mask.sum()))
                self.tokens_per_step = sum(made) / len(made)
                return (b,)
            d = rng.integers(0, size.vocab, (size.batch, size.ctx + 1)).astype(np.int32)
            return (Batch(d[:, :-1].copy(), d[:, 1:].copy(), np.ones((size.batch, size.ctx), np.float32), 0),)

        made = []

        def run(batch):
            return tr.train_step(batch)

        run.optimizer_kind = "scdg trainer"
        return run, make_batch, lambda: None

    def version(self):
        sys.path.insert(0, str(REPO / "src"))
        if self.backend == "mlx":
            import mlx.core as mx
            return mx.__version__
        import torch
        return torch.__version__

    def device_name(self):
        return _backend(self.backend).device_name()

    def reset_peak(self):
        _backend(self.backend).reset_peak()

    def peak_bytes(self):
        return _backend(self.backend).peak_bytes()


def worker(spec: dict) -> dict:
    size = SIZES[spec["size"]]
    if spec.get("batch"):
        size = type(size)(**{**size.__dict__, "batch": spec["batch"]})
    fw = spec["fw"]
    m = _ScdgAdapter(fw.split("-", 1)[1], spec.get("lengths", "full")) if fw.startswith("scdg-") else _backend(fw)
    S = spec["seeds"]
    t0 = time.perf_counter()
    run, make_batch, _ = m.build(size, S, spec["compile"], seed=spec.get("seed", 0))
    batches = [make_batch(i) for i in range(4)]
    m.reset_peak()
    first = time.perf_counter()
    loss0 = float(run(*batches[0]))
    first_step_s = time.perf_counter() - first
    for i in range(spec["warmup"]):
        run(*batches[(i + 1) % 4])
    if spec.get("barrier"):  # parallel run: every process starts its timed window together
        _barrier(Path(spec["barrier"]), spec["procs"], spec.get("seed", 0))
    times = []
    wall0 = time.time()
    deadline = time.perf_counter() + spec["seconds"]
    i = 0
    while (time.perf_counter() < deadline or i < spec["min_steps"]) and i < spec["max_steps"]:
        t = time.perf_counter()
        loss = run(*batches[i % 4])
        times.append(time.perf_counter() - t)
        i += 1
    loss_last = float(loss)
    wall1 = time.time()
    step = statistics.median(times)
    tokens = getattr(m, "tokens_per_step", None) or S * size.batch * size.ctx
    tok_s = tokens / step
    return {
        "ok": loss_last == loss_last and loss_last < 1e9,  # finite
        "framework": spec["fw"],
        "framework_version": m.version(),
        "device": m.device_name(),
        "size": size.name,
        "model": size.as_dict(),
        "seeds": S,
        "compile": spec["compile"],
        "lengths": spec.get("lengths", "full") if fw.startswith("scdg-") else "full",
        "env": {k: v for k, v in os.environ.items() if k.startswith("SCDG_")},
        "optimizer": getattr(run, "optimizer_kind", "mlx.AdamW"),
        "steps_timed": len(times),
        "step_s_median": step,
        "step_s_p10": sorted(times)[len(times) // 10],
        "step_s_p90": sorted(times)[(9 * len(times)) // 10],
        "first_step_s": first_step_s,
        "setup_s": first - t0,
        "tokens_per_step": tokens,
        "tokens_per_s": tok_s,
        "tokens_per_s_per_seed": tok_s / S,
        "tflops": tok_s * size.flops_per_token() / 1e12,
        "peak_mem_gb": m.peak_bytes() / 1e9,
        "loss_first": loss0,
        "loss_last": loss_last,
        "window": [wall0, wall1],  # wall-clock timed window, to check that parallel processes overlapped
        "tokens_timed": tokens * len(times),
    }


def _barrier(d: Path, n: int, me: int, timeout: float = 1800.0) -> None:
    """Wait until all ``n`` processes have built and warmed up, so their timed windows coincide."""
    (d / f"ready-{me}").touch()
    t0 = time.time()
    while len(list(d.glob("ready-*"))) < n:
        if time.time() - t0 > timeout:
            raise TimeoutError("parallel processes never all became ready")
        time.sleep(0.05)


# --------------------------------------------------------------------------- driver


def _launch(spec: dict) -> subprocess.Popen:
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    return subprocess.Popen(
        [sys.executable, str(HERE / "bench.py"), "--worker", json.dumps(spec)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )


def _collect(p: subprocess.Popen, spec: dict, timeout: float) -> dict:
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        return {**_label(spec), "ok": False, "error": f"timeout after {timeout:.0f}s"}
    for line in reversed(out.strip().splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    lines = [ln for ln in (err or out or "").strip().splitlines() if ln.strip()]
    return {**_label(spec), "ok": False, "error": lines[-1].strip() if lines else f"exit {p.returncode}"}


def _label(spec: dict) -> dict:
    return {"framework": spec["fw"], "size": spec["size"], "seeds": spec["seeds"], "compile": spec["compile"],
            "lengths": spec.get("lengths", "full")}


def run_one(spec: dict, timeout: float) -> dict:
    return _collect(_launch(spec), spec, timeout)


def run_parallel(spec: dict, n: int, timeout: float) -> dict:
    """n single-seed processes at once; aggregate throughput over their common timed window.

    The processes wait for each other after warm-up and then time the same wall-clock window. The
    total counts every process's timed tokens over the span from the first start to the last end,
    and the run is reported as failed if the windows overlap for less than 80% of that span (a
    summed rate over windows that did not overlap would overstate parallel throughput)."""
    import tempfile

    with tempfile.TemporaryDirectory() as bar:
        procs = [_launch({**spec, "seed": k, "procs": n, "barrier": bar}) for k in range(n)]
        res = [_collect(p, spec, timeout) for p in procs]
    if not all(r.get("ok") for r in res):
        errs = [r.get("error", "not finite") for r in res if not r.get("ok")]
        return {**_label(spec), "mode": f"{n} processes", "ok": False, "error": errs[0]}
    start = min(r["window"][0] for r in res)
    end = max(r["window"][1] for r in res)
    common = min(r["window"][1] for r in res) - max(r["window"][0] for r in res)
    overlap = common / (end - start) if end > start else 0.0
    agg = dict(res[0])
    agg["mode"] = f"{n} processes"
    agg["seeds"] = n
    agg["overlap"] = overlap
    agg["tokens_per_s"] = sum(r["tokens_timed"] for r in res) / (end - start)
    agg["tokens_per_s_per_seed"] = agg["tokens_per_s"] / n
    agg["tflops"] = agg["tokens_per_s"] * res[0]["tflops"] / res[0]["tokens_per_s"]
    agg["step_s_median"] = max(r["step_s_median"] for r in res)
    mems = [r["peak_mem_gb"] for r in res if r["peak_mem_gb"] >= 0]
    agg["peak_mem_gb"] = sum(mems) if mems else -1.0
    if overlap < 0.8:
        agg["ok"] = False
        agg["error"] = f"timed windows overlapped for only {overlap:.0%} of the span"
    return agg


def machine_info() -> dict:
    info = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }
    if sys.platform == "darwin":  # chip and model id only; no hostname (the repo is public)
        for key, name in [("machdep.cpu.brand_string", "chip"), ("hw.model", "model"), ("hw.memsize", "mem_bytes")]:
            try:
                info[name] = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True).stdout.strip()
            except OSError:
                pass
    return info


def fmt_row(r: dict) -> str:
    mode = r.get("mode") or (f"{r['seeds']} stacked" if r["seeds"] > 1 else "1 seed")
    if r.get("lengths") == "sentences":
        mode += ", sentence batches"
    comp = "yes" if r["compile"] else "no"
    if not r.get("ok"):
        return f"| {r['size']} | {r['framework']} | {comp} | {mode} | failed: {str(r.get('error', ''))[:70]} | | | |"
    return (
        f"| {r['size']} | {r['framework']} | {comp} | {mode} | {r['tokens_per_s']:,.0f} | "
        f"{r['tokens_per_s_per_seed']:,.0f} | {r['tflops']:.3f} | "
        f"{'n/a' if r['peak_mem_gb'] < 0 else format(r['peak_mem_gb'], '.2f')} |"
    )


def _name(r: dict) -> str:
    return r["framework"] + (" + compile" if r["compile"] else "")


def summarize(results: list[dict], meta: dict) -> str:
    ok = [r for r in results if r.get("ok")]
    lines = [
        "# Mac Mini throughput benchmark",
        "",
        f"- Date (UTC): {meta['date']}",
        f"- Machine: {meta['machine'].get('chip', meta['machine']['machine'])} "
        f"({meta['machine'].get('model', '')}), {meta['machine']['platform']}",
        f"- Versions: {meta['versions']}",
        f"- Timed for {meta['seconds']} s per configuration after {meta['warmup']} warm-up steps; median step time.",
        "",
        "Tokens/s counts every seed's tokens. TFLOP/s uses 6 x parameters + attention per token.",
        "Rows named scdg-mlx / scdg-torch time the repository's own trainer (src/scdg) at the same size, one seed.",
        "",
        "| Size | Framework | Compiled | Seeds | Tokens/s (all) | Tokens/s per seed | TFLOP/s | Peak mem (GB) |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    lines += [fmt_row(r) for r in results]
    lines.append("")

    # ---- decisions
    lines.append("## What this says")
    lines.append("")
    for size in dict.fromkeys(r["size"] for r in results):
        rs = [r for r in ok if r["size"] == size and not r["framework"].startswith("scdg-")]
        if not rs:
            continue
        best1 = max([r for r in rs if r["seeds"] == 1], key=lambda r: r["tokens_per_s"], default=None)
        if not best1:
            continue
        lines.append(
            f"- **{size}**: fastest single seed is {_name(best1)} at {best1['tokens_per_s']:,.0f} tokens/s "
            f"({best1['tflops']:.3f} TFLOP/s)."
        )
        options = {"one after another": 1.0}
        for r in rs:
            if r["seeds"] == N_SEEDS:
                key = f"{r.get('mode') or 'stacked'} ({_name(r)})"
                options[key] = r["tokens_per_s"] / best1["tokens_per_s"]
        pick = max(options, key=options.get)
        others = ", ".join(f"{k} {v:.2f}x" for k, v in sorted(options.items(), key=lambda kv: -kv[1]) if k != pick)
        lines.append(f"  - {N_SEEDS} seeds: best is {pick} ({options[pick]:.2f}x sequential); {others}.")
        for fw in ("mlx", "torch"):
            on = [r for r in rs if r["framework"] == fw and r["compile"] and r["seeds"] == 1 and not r.get("mode")]
            off = [r for r in rs if r["framework"] == fw and not r["compile"] and r["seeds"] == 1 and not r.get("mode")]
            if on and off:
                lines.append(f"  - {fw}: compiling the step gives {on[0]['tokens_per_s'] / off[0]['tokens_per_s']:.2f}x.")
        for r in ok:
            if r["size"] == size and r["framework"].startswith("scdg-") and not r.get("mode"):
                fw = r["framework"].removeprefix("scdg-")
                ref = max((x["tokens_per_s"] for x in rs if x["framework"] == fw and x["seeds"] == 1), default=0)
                if ref:
                    lines.append(
                        f"  - the repository trainer ({fw}) runs at {r['tokens_per_s'] / ref:.0%} of the "
                        f"benchmark model's best single-seed speed."
                    )

    repo = [r for r in ok if r["framework"].startswith("scdg-")]
    if repo:
        lines += ["", "## Repository trainer (src/scdg)", ""]
        for size in dict.fromkeys(r["size"] for r in repo):
            for fw in dict.fromkeys(r["framework"] for r in repo if r["size"] == size):
                rows = [r for r in repo if r["size"] == size and r["framework"] == fw]
                one = next((r for r in rows if not r.get("mode")), None)
                mem = "" if not one or one["peak_mem_gb"] < 0 else f", peak {one['peak_mem_gb']:.2f} GB"
                parts = [f"1 process {one['tokens_per_s']:,.0f} tokens/s{mem}"] if one else []
                for r in rows:
                    if r.get("mode"):
                        gain = f" ({r['tokens_per_s'] / one['tokens_per_s']:.2f}x one)" if one else ""
                        parts.append(f"{r['mode']} {r['tokens_per_s']:,.0f} tokens/s in all{gain}")
                lines.append(f"- **{size}, {fw}**: " + "; ".join(parts) + ".")
        best = max(repo, key=lambda r: r["tokens_per_s"])
        lines.append(
            f"- Fastest: {best['framework']} {best.get('mode') or '1 process'} "
            f"({best['tokens_per_s']:,.0f} tokens/s{', scored tokens only' if best.get('lengths') == 'sentences' else ''})."
        )

    main = [r for r in ok if r["size"] == "main" and not r["framework"].startswith("scdg-")]
    if main:
        by_fw = {}
        for r in main:
            by_fw[r["framework"]] = max(by_fw.get(r["framework"], 0), r["tokens_per_s"])
        winner = max(by_fw, key=by_fw.get)
        lines.append("")
        if len(by_fw) == 2:
            other = min(by_fw, key=by_fw.get)
            lines.append(
                f"**Framework for all reported runs: {winner}** "
                f"({by_fw[winner] / by_fw[other]:.2f}x {other} on the ~10M main model, best setting each)."
            )
        best = max(main, key=lambda r: r["tokens_per_s"])
        hours = MAIN_RUN_TOKENS / best["tokens_per_s_per_seed"] / 3600
        per_seed_eff = MAIN_RUN_TOKENS * N_SEEDS / best["tokens_per_s"] / 3600 if best["seeds"] > 1 else hours * N_SEEDS
        lines.append(
            f"- One ~10M run on 200M tokens: about {hours:.1f} h in its best setting; "
            f"{N_SEEDS} seeds of one language: about {per_seed_eff:.1f} h."
        )
        lines.append(
            f"- Measured {best['tflops']:.2f} TFLOP/s (all seeds). The brief's full Mac queue (~216 runs) "
            f"would take about {QUEUE_DAYS_AT_1_TFLOPS / max(best['tflops'], 1e-9):.0f} days at this rate "
            f"(brief assumed 42-84 days at 1-0.5 TFLOP/s)."
        )
    return "\n".join(lines) + "\n"


def plan(args) -> tuple[list[dict], list[dict]]:
    sizes = args.sizes.split(",")
    fws = args.frameworks.split(",")
    base = dict(warmup=args.warmup, seconds=args.seconds, min_steps=args.min_steps, max_steps=args.max_steps)
    if args.batch:
        base["batch"] = args.batch
    procs = [int(n) for n in str(args.parallel).split(",") if n.strip()] if not args.no_parallel else []
    repo = dict(lengths=args.lengths)
    singles, parallel = [], []
    for size in sizes:
        if not args.repo_only:
            for fw in fws:
                for comp in (False, True):
                    if fw == "torch" and comp and args.no_torch_compile:
                        continue
                    for S in (1, N_SEEDS):
                        singles.append({**base, "size": size, "fw": fw, "compile": comp, "seeds": S})
                if size == "main":
                    for n in procs:
                        parallel.append({**base, "size": size, "fw": fw, "compile": fw == "mlx", "seeds": 1, "procs": n})
        if not args.no_repo_trainer:
            # cross-check: the repository's own trainer at the same size (it compiles MLX itself)
            for fw in fws:
                singles.append({**base, **repo, "size": size, "fw": f"scdg-{fw}", "compile": fw == "mlx", "seeds": 1})
                if size == "main" or args.repo_only:
                    for n in procs:
                        parallel.append({**base, **repo, "size": size, "fw": f"scdg-{fw}", "compile": fw == "mlx",
                                         "seeds": 1, "procs": n})
    return singles, parallel


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--worker", help=argparse.SUPPRESS)
    ap.add_argument("--sizes", default="bible,main,bytes,scale30")
    ap.add_argument("--frameworks", default="mlx,torch")
    ap.add_argument("--seconds", type=float, default=30.0, help="timed seconds per configuration")
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--min-steps", type=int, default=10)
    ap.add_argument("--max-steps", type=int, default=100000)
    ap.add_argument("--batch", type=int, default=0, help="override sequences per step per seed")
    ap.add_argument("--timeout", type=float, default=900.0, help="seconds before a configuration is killed")
    ap.add_argument("--cooldown", type=float, default=3.0, help="seconds of rest between configurations")
    ap.add_argument("--no-parallel", action="store_true", help="skip the processes-at-once comparison")
    ap.add_argument("--parallel", default=str(N_SEEDS),
                    help="processes to run at once for the parallel comparison, comma-separated (e.g. 2,3)")
    ap.add_argument("--repo-only", action="store_true",
                    help="time only the repository trainer (scdg-*), skipping the benchmark models")
    ap.add_argument("--lengths", choices=["full", "sentences"], default="full",
                    help="repository-trainer batches: full-length random rows, or padded sentence-length rows")
    ap.add_argument("--no-torch-compile", action="store_true")
    ap.add_argument("--no-repo-trainer", action="store_true", help="skip timing src/scdg's own trainer")
    ap.add_argument("--quick", action="store_true", help="main size only, 15 s per configuration")
    ap.add_argument("--smoke", action="store_true", help="CI: tiny model, few steps, CPU is fine")
    ap.add_argument("--out", default=str(REPO / "results" / "bench"))
    args = ap.parse_args(argv)

    if args.worker:
        print(json.dumps(worker(json.loads(args.worker))), flush=True)
        return 0

    if args.quick:
        args.sizes, args.seconds = "main", 15.0
    if args.smoke:
        args.sizes, args.seconds, args.warmup, args.min_steps, args.max_steps = "smoke", 0.0, 1, 3, 3
        args.no_parallel, args.cooldown = True, 0.0

    singles, parallel = plan(args)
    n = len(singles) + len(parallel)
    print(f"Running {n} configurations (each in its own process). Keep the machine otherwise idle.", flush=True)
    results = []
    for k, spec in enumerate(singles, 1):
        r = run_one(spec, args.timeout)
        results.append(r)
        print(f"[{k}/{n}] " + fmt_row(r), flush=True)
        time.sleep(args.cooldown)
    for k, spec in enumerate(parallel, len(singles) + 1):
        r = run_parallel(spec, spec["procs"], args.timeout)
        results.append(r)
        print(f"[{k}/{n}] " + fmt_row(r), flush=True)
        time.sleep(args.cooldown)

    versions = {}
    for r in results:
        if r.get("framework_version"):
            versions[r["framework"]] = r["framework_version"]
    meta = {
        "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "machine": machine_info(),
        "versions": versions,
        "seconds": args.seconds,
        "warmup": args.warmup,
        "argv": sys.argv[1:],
    }
    summary = summarize(results, meta)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = meta["date"].replace(":", "").replace("-", "")
    tag = "smoke" if args.smoke else ("quick" if args.quick else "full")
    (out / f"{stem}-{tag}.json").write_text(json.dumps({"meta": meta, "results": results}, indent=2) + "\n")
    (out / f"{stem}-{tag}.md").write_text(summary)
    print("\n" + summary)
    print(f"Saved {out / f'{stem}-{tag}.md'} and .json")
    return 0 if any(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
