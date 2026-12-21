#!/usr/bin/env python3
"""Checkpointed, auto-resuming training queue for the Mac Mini (brief §10, §13).

Runs the jobs in a TOML queue file one after another, in file order (the brief's queue
order: 1 seed per language first, then seeds 2-3, counterfactual, byte control,
robustness, 30M scale check). State lives outside the git checkout, so it survives
reboots, ``actions/checkout`` cleaning the workspace, and the GitHub 5-day job limit.

Contract with the training command (``python -m scdg.train`` already meets it):
  * it writes checkpoints atomically and resumes from the latest one when it is
    started again with the same arguments (the runner adds ``--resume``);
  * it exits 0 only when the run is complete.

So after a crash, power cut, reboot or cancelled GitHub job, starting the runner again
continues the interrupted job from its last checkpoint (at most ~30 minutes lost) and
then carries on down the queue. A job that fails ``max_attempts`` times is marked
failed and skipped; ``reset`` puts it back.

Queue file (TOML):

    [defaults]                 # optional, applies to every job
    max_attempts = 3
    env = { OMP_NUM_THREADS = "8" }

    [[job]]
    id  = "un-eng-bpe-s0"      # unique, stable: state is keyed by it
    cmd = "python -m scdg.train --data {data}/un/eng --tokenizer bpe --seed 0 --out {runs}/un/eng/bpe/seed0"

``{home}``, ``{runs}`` and ``{data}`` expand to $SCDG_HOME, $SCDG_HOME/runs and the data
directory: $SCDG_DATA if set, else $SCDG_HOME/data. ``{repo}`` is the repository checkout this
script lives in (its data/ holds corpora built in place, e.g. data/processed/un). The queue file is re-read before every job, so jobs can be appended
(or the order changed) while the runner is busy.

Commands:
    queue_runner.py run    --queue configs/mac_queue.toml [--max-hours 118] [--host-lock PATH]
    queue_runner.py status --queue configs/mac_queue.toml
    queue_runner.py reset  --queue configs/mac_queue.toml JOB_ID [JOB_ID ...]
"""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import shlex
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    try:
        import tomli as tomllib  # type: ignore[no-redef]
    except ModuleNotFoundError:
        sys.exit("queue_runner.py needs Python 3.11+ (or `pip install tomli`)")

PENDING, RUNNING, DONE, FAILED = "pending", "running", "done", "failed"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    print(f"[queue {now()}] {msg}", flush=True)


def scdg_home() -> Path:
    return Path(os.environ.get("SCDG_HOME", Path.home() / "scdg")).expanduser()


# --------------------------------------------------------------------------- queue + state


def load_queue(path: Path) -> list[dict]:
    with open(path, "rb") as f:
        q = tomllib.load(f)
    defaults = q.get("defaults", {})
    jobs, seen = [], set()
    home = scdg_home()
    data = Path(os.environ["SCDG_DATA"]).expanduser() if os.environ.get("SCDG_DATA") else home / "data"
    repo = Path(__file__).resolve().parents[1]
    subst = {"home": str(home), "runs": str(home / "runs"), "data": str(data), "repo": str(repo)}
    for j in q.get("job", []):
        j = {**defaults, **j, "env": {**defaults.get("env", {}), **j.get("env", {})}}
        if "id" not in j or "cmd" not in j:
            raise ValueError(f"every [[job]] needs id and cmd: {j}")
        if j["id"] in seen:
            raise ValueError(f"duplicate job id {j['id']!r}")
        seen.add(j["id"])
        j["cmd"] = j["cmd"].format(**subst)
        j.setdefault("max_attempts", 3)
        j.setdefault("resume_flag", "--resume")
        j.setdefault("cwd", None)
        jobs.append(j)
    return jobs


class State:
    """JSON file of per-job status; every write is atomic (temp file + rename)."""

    def __init__(self, path: Path):
        self.path = path
        self.data = json.loads(path.read_text()) if path.exists() else {"jobs": {}}

    def job(self, jid: str) -> dict:
        return self.data["jobs"].setdefault(jid, {"status": PENDING, "attempts": 0, "history": []})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2) + "\n")
        os.replace(tmp, self.path)


@contextmanager
def file_lock(path: Path, blocking: bool, what: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+")
    try:
        flags = fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB)
        try:
            fcntl.flock(fh, flags)
        except BlockingIOError:
            raise SystemExit(f"another {what} holds {path}; exiting")
        yield
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


@contextmanager
def host_lock(path: Path, poll: float = 5.0):
    """Machine-wide lock shared with other projects; waits, but gives up if the runner is stopped."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+")
    try:
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if _stop_signal:
                    raise Stop
                time.sleep(poll)
        yield
    finally:
        try:
            fcntl.flock(fh, fcntl.LOCK_UN)
        finally:
            fh.close()


def next_job(jobs: list[dict], state: State) -> dict | None:
    for j in jobs:
        s = state.job(j["id"])
        if s["status"] in (DONE, FAILED):
            continue
        return j
    return None


# --------------------------------------------------------------------------- running


class Stop(Exception):
    pass


_stop_signal: list[int] = []


def _on_signal(signum, _frame):
    _stop_signal.append(signum)


def run_job(j: dict, st: dict, logs: Path, deadline: float | None, poll: float = 1.0) -> int | None:
    """Run one job to completion. Returns its exit code, or None if the runner was stopped."""
    cmd = j["cmd"]
    if j["resume_flag"] and j["resume_flag"] not in shlex.split(cmd):
        cmd = f"{cmd} {j['resume_flag']}"
    env = {**os.environ, **{k: str(v) for k, v in j["env"].items()}}
    logs.mkdir(parents=True, exist_ok=True)
    logf = open(logs / f"{j['id']}.log", "a")
    logf.write(f"\n===== {now()} attempt {st['attempts'] + 1}: {cmd}\n")
    logf.flush()
    p = subprocess.Popen(
        cmd, shell=True, cwd=j["cwd"], env=env, stdout=logf, stderr=subprocess.STDOUT, start_new_session=True
    )
    log(f"started {j['id']} (pid {p.pid}): {cmd}")
    try:
        while True:
            try:
                return p.wait(timeout=poll)
            except subprocess.TimeoutExpired:
                pass
            if _stop_signal or (deadline and time.time() > deadline):
                why = f"signal {_stop_signal[0]}" if _stop_signal else "--max-hours reached"
                log(f"stopping {j['id']} ({why}); it resumes from its last checkpoint next time")
                _terminate(p)
                return None
    finally:
        logf.close()


def _terminate(p: subprocess.Popen, grace: float = 60.0) -> None:
    try:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
    except ProcessLookupError:
        pass


def cmd_run(args) -> int:
    home = scdg_home()
    qdir = home / "queue"
    state_path = qdir / "state.json"
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGHUP, _on_signal)
    deadline = time.time() + args.max_hours * 3600 if args.max_hours else None

    with file_lock(qdir / "runner.lock", blocking=False, what="queue runner"):
        state = State(state_path)
        # a job still marked running was interrupted (reboot, crash, cancelled job): resume it
        for jid, s in state.data["jobs"].items():
            if s["status"] == RUNNING:
                s["status"] = PENDING
                s["history"].append({"at": now(), "event": "interrupted; will resume"})
                log(f"{jid} was interrupted; resuming it first")
        state.save()

        while not _stop_signal:
            if deadline and time.time() > deadline:
                log("--max-hours reached; not starting another job")
                break
            if args.refresh_cmd:  # e.g. fetch the latest queue file from origin/main
                rc = subprocess.call(args.refresh_cmd, shell=True)
                if rc:
                    log(f"refresh command exited {rc}; using the queue file as it is")
            jobs = load_queue(Path(args.queue))  # re-read: jobs may be appended while running
            j = next_job(jobs, state)
            if j is None:
                log("queue empty: every job is done or failed")
                break
            st = state.job(j["id"])
            if args.host_lock:
                log(f"waiting for host lock {args.host_lock}")
            try:
                with host_lock(Path(args.host_lock)) if args.host_lock else _null():
                    st.update(status=RUNNING, started=now())
                    state.save()
                    t0 = time.time()
                    rc = run_job(j, st, qdir / "logs", deadline)
            except Stop:
                break
            hours = (time.time() - t0) / 3600
            if rc is None:  # stopped by us: does not count as a failed attempt
                st["status"] = PENDING
                st["history"].append({"at": now(), "event": "stopped", "hours": round(hours, 3)})
                state.save()
                break
            st["attempts"] += 1
            st["history"].append({"at": now(), "event": "exit", "code": rc, "hours": round(hours, 3)})
            if rc == 0:
                st["status"] = DONE
                st["finished"] = now()
                log(f"done {j['id']} in {hours:.2f} h")
            elif st["attempts"] >= j["max_attempts"]:
                st["status"] = FAILED
                log(f"FAILED {j['id']} (exit {rc}, {st['attempts']} attempts); see logs/{j['id']}.log")
            else:
                st["status"] = PENDING
                log(f"{j['id']} exited {rc}; retrying in {args.retry_wait:.0f}s (attempt {st['attempts']})")
                state.save()
                _sleep(args.retry_wait)
            state.save()
    failed = [k for k, s in state.data["jobs"].items() if s["status"] == FAILED]
    return 1 if failed and args.fail_on_failed else 0


@contextmanager
def _null():
    yield


def _sleep(seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end and not _stop_signal:
        time.sleep(min(1.0, end - time.time()))


def cmd_status(args) -> int:
    state = State(scdg_home() / "queue" / "state.json")
    jobs = load_queue(Path(args.queue))
    counts: dict[str, int] = {}
    print(f"{'job':40s} {'status':8s} {'tries':>5s} {'hours':>7s}")
    for j in jobs:
        s = state.data["jobs"].get(j["id"], {"status": PENDING, "attempts": 0, "history": []})
        hours = sum(h.get("hours", 0) for h in s["history"])
        counts[s["status"]] = counts.get(s["status"], 0) + 1
        print(f"{j['id']:40s} {s['status']:8s} {s['attempts']:5d} {hours:7.2f}")
    print("  ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    return 0


def cmd_reset(args) -> int:
    with file_lock(scdg_home() / "queue" / "runner.lock", blocking=False, what="queue runner"):
        state = State(scdg_home() / "queue" / "state.json")
        for jid in args.ids:
            s = state.job(jid)
            s.update(status=PENDING, attempts=0)
            s["history"].append({"at": now(), "event": "reset"})
            print(f"reset {jid}")
        state.save()
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="run the queue until it is empty, stopped, or --max-hours")
    r.add_argument("--queue", required=True)
    r.add_argument("--max-hours", type=float, default=0, help="stop (and checkpoint-resume later) after this long")
    r.add_argument(
        "--host-lock",
        default=None,
        help="lock file shared with other projects on this machine; held while each job runs",
    )
    r.add_argument("--retry-wait", type=float, default=60.0)
    r.add_argument("--refresh-cmd", default=None, help="shell command run before each job to update --queue")
    r.add_argument("--fail-on-failed", action="store_true", help="exit 1 if any job is marked failed")
    s = sub.add_parser("status")
    s.add_argument("--queue", required=True)
    z = sub.add_parser("reset", help="mark jobs pending again with 0 attempts")
    z.add_argument("--queue", required=True)
    z.add_argument("ids", nargs="+")
    args = ap.parse_args(argv)
    return {"run": cmd_run, "status": cmd_status, "reset": cmd_reset}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
