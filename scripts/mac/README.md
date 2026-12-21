# Mac Mini: benchmark, self-hosted runner and training queue

The Mac Mini (Apple M2, 16 GB unified memory) runs every reported ~10M-parameter run (brief §13).
This folder sets it up. Three parts:

1. **Throughput benchmark** (do this first; no runner needed): decides MLX vs PyTorch for all reported runs.
2. **Self-hosted GitHub Actions runner** with the `mac-mini` label, so GitHub launches the Mac's jobs.
3. **Training queue** that checkpoints and resumes by itself after a crash, reboot, power cut or the 5-day job limit.

Terms: **MLX** is Apple's array framework for Apple silicon. **MPS** (Metal Performance Shaders) is PyTorch's
Apple-GPU backend. **Seed stacking** trains a language's 3 seeds as one batched model. `mx.compile` fuses
MLX operations into fewer GPU kernels. **UPS** is an uninterruptible power supply.

## 1. Benchmark (one command)

You need Python 3.11+ (`brew install python@3.12` if `python3 --version` says 3.9). Then, in a clone of the repo:

```bash
bash scripts/bench/run.sh            # all sizes, about 30-45 minutes
bash scripts/bench/run.sh --quick    # ~10M main size only, about 10 minutes
```

The first run creates `~/scdg/venv` with MLX and PyTorch. Close other heavy apps (and pause the Lean
runner if it is busy) so the numbers are clean. It prints a table and a short "What this says" section and
saves `results/bench/<UTC time>-full.{md,json}`; commit those two files (or paste the printed summary into
the project thread).

What it measures, per size (Bible ~2.6M, main ~12.6M including embeddings, byte-level control, 30M scale check):

| Setting | Values |
| --- | --- |
| Framework | MLX on the GPU; PyTorch on MPS |
| Compiled step | `mx.compile` / `torch.compile`, on and off |
| Seeds | 1 seed; 3 seeds stacked; (main size) 3 single-seed processes at once |
| Cross-check | the repository's own trainer (`src/scdg`) at the same size, one seed |

Each configuration runs in its own process for 30 s after warm-up on random tokens (throughput only), and
reports tokens/s, achieved TFLOP/s (6 × parameters + attention, per token), and peak memory. The summary names
the faster framework, the best way to train 3 seeds, and what the measured TFLOP/s means for the brief's
~216-run queue (42 days at 1 TFLOP/s). Stacked seeds stay independent: each has its own init, batch and
gradient clipping (tested in `tests/test_bench.py`).

Afterwards, `configs/*.yaml` `backend:` should be set to the winner for the Mac arms (one framework for all
reported runs).

**Repository trainer only, on realistic batches.** Training batches hold one sentence per row, padded to the
batch's longest row, so full-length random rows overstate both trainers. Both trainers skip padded work
(length-grouped micro-batches; `SCDG_GROUPED=0` turns it off), so compare them on padded sentence batches,
where tokens/s counts scored tokens only:

```bash
bash scripts/bench/run.sh --sizes main,bible --batch 32 --repo-only --lengths sentences --parallel 2,3
```

`--parallel 2,3` times 2 and 3 single-seed processes at once (default 3). MLX trainer settings, read from the
environment by every process: `SCDG_MLX_COMPILE=0` (eager instead of compiled), `SCDG_MLX_CACHE_GB=<GB>`
(cap MLX's cache of freed buffers per process, which helps several processes share 16 GB), and
`SCDG_GROUP_OVERHEAD=<cost>` (larger means fewer, more padded micro-batches; MLX default 1e6, torch 3e5).

## 2. Self-hosted runner

**Security first.** This repository is public, and GitHub recommends self-hosted runners only for private
repositories, because a pull request from a fork can change a workflow to run code on your machine
([GitHub docs](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)).
Before registering the runner:

- Settings → Actions → General, in the section on fork pull request workflows from outside
  collaborators: choose the strictest option (approval required for **all** external contributors, not
  only first-time ones). Never approve a fork PR that touches `.github/workflows/`.
- The Mac workflows here run only on `workflow_dispatch`, `schedule` and pushes to `main`, never on
  `pull_request`.
- Run the runner as a separate **standard (non-admin) macOS user**, e.g. `scdg-runner`, with no SSH keys,
  tokens or personal files. Keep it apart from the Lean project's runner user and folder.

**Register** (as the runner user):

1. On GitHub: repository → Settings → Actions → Runners → **New self-hosted runner** → macOS, ARM64.
   Copy the download and `config.sh` commands it shows (the token expires after an hour).
2. Download into its own folder, separate from the Lean project's runner, e.g. `~/actions-runner-scdg`.
3. Configure with a separate label and name:

   ```bash
   ./config.sh --url https://github.com/pikulsomesh/same-content-different-grammar \
     --token <TOKEN FROM THE PAGE> --name mac-mini-scdg --labels mac-mini,scdg --work _work --unattended
   ```

   GitHub adds `self-hosted`, `macOS` and `ARM64` itself. Every Mac workflow here (`mac-queue.yml`,
   `mac-bench.yml`, and `train-matrix.yml` with `runs_on: mac-mini`) targets `[self-hosted, mac-mini]`.
   A repository's runner only takes that repository's jobs, so the Lean project's runner (registered to its
   own repository, in its own folder) never picks these up, and vice versa.
4. Install it as a service so it starts at login: `./svc.sh install && ./svc.sh start`.
5. Keep the Mac up: System Settings → Energy → turn on *Start up automatically after a power failure* and
   *Prevent automatic sleeping when the display is off*; enable automatic login for the runner user (the
   service is a LaunchAgent and starts at login). A small UPS is in the brief's budget.
6. Turn the Mac workflows on: Settings → Secrets and variables → Actions → Variables → New repository
   variable `MAC_RUNNER_ENABLED` = `true`.

**Concurrency, and sharing the Mac with the Lean project**

- One registered runner runs one job at a time, so at most one job from this repository runs on the Mac
  (the queue and benchmark workflows also share the concurrency group `mac-mini-queue`).
- GitHub concurrency groups cannot span repositories, so the two projects share a **machine-wide lock**,
  `/Users/Shared/gpu-jobs.lock`. The queue runner holds it while each training job runs. In the Lean
  project's self-hosted workflow, wrap memory-heavy steps so they wait instead of competing for memory:

  ```bash
  python3 /path/to/scripts/mac/with_host_lock.py -- lake build
  ```

  (Standard library only; works with macOS's built-in Python.) A ~10M training run needs a few GB, so if the
  Lean builds are light you can skip the wrapper; set `HOST_LOCK=""` to turn the lock off here.

## 3. Training queue

`configs/mac_queue.toml` lists jobs in run order (brief §10: 1 seed per language → seeds 2–3 → counterfactual
→ byte control → robustness → 30M scale check). `.github/workflows/mac-queue.yml` runs
`scripts/mac/run_queue.sh`, which runs `scripts/queue_runner.py` on the Mac:

- Jobs run top to bottom. Finished jobs are remembered by `id` in `~/scdg/queue/state.json`, outside the
  git checkout (which `actions/checkout` cleans), so never reuse or rename an id.
- Each job gets `--resume`; `python -m scdg.train` checkpoints atomically every 30 minutes and resumes from
  the latest checkpoint, so an interruption costs at most ~30 minutes of training.
- A job marked running when the runner starts was interrupted, and resumes first. A failing job is retried
  (default 3 attempts), then marked failed and skipped; `queue_runner.py reset --queue … ID` retries it.
- Before every job the runner re-reads the queue from `origin/main`, so pushing a queue edit takes effect at
  the next job boundary.
- The workflow is triggered every 3 hours, on pushes that change the queue file, and by hand (Actions →
  Mac Mini queue → Run workflow). The runner stops cleanly at 118 hours, under GitHub's 5-day self-hosted job
  limit ([limits](https://docs.github.com/en/actions/reference/limits)); the next trigger resumes. After a
  reboot the next scheduled trigger restarts it within 3 hours.
- `caffeinate` keeps the Mac awake while jobs run. Logs are in `~/scdg/queue/logs/<id>.log`.

Run by hand, or check on it:

```bash
bash scripts/mac/run_queue.sh                                   # same as the workflow
~/scdg/venv/bin/python scripts/queue_runner.py status --queue configs/mac_queue.toml
```

Data and checkpoints live under `~/scdg/data` and `~/scdg/runs` (`{data}` and `{runs}` in the queue file).
The first job in the queue is a one-minute smoke run that checks the whole path on the Mac.

Not done yet: copying each finished run's metrics from `~/scdg/runs` into `results/` and opening a pull
request with them.
