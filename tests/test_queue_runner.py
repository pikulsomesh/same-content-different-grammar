"""Queue runner: order, retries, resume after interruption, stop signal (scripts/queue_runner.py)."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts" / "queue_runner.py"

# A fake trainer: counts to N, "checkpointing" its position to a file; resumes from it.
FAKE = textwrap.dedent(
    """
    import sys, time, pathlib
    out = pathlib.Path(sys.argv[1]); n = int(sys.argv[2]); crash_at = int(sys.argv[3]); sleep = float(sys.argv[4])
    out.mkdir(parents=True, exist_ok=True)
    ck = out / "ckpt"
    step = int(ck.read_text()) if ck.exists() else 0
    (out / "starts").open("a").write(f"{step} {'--resume' in sys.argv}\\n")
    while step < n:
        step += 1
        ck.write_text(str(step))
        time.sleep(sleep)
        if step == crash_at and not (out / "crashed").exists():
            (out / "crashed").write_text("1"); sys.exit(3)
    (out / "done").write_text("1")
    """
)


def _setup(tmp_path, jobs_toml: str):
    (tmp_path / "fake.py").write_text(FAKE)
    q = tmp_path / "queue.toml"
    q.write_text(jobs_toml.replace("FAKE", f"{sys.executable} {tmp_path / 'fake.py'}"))
    env = dict(os.environ, SCDG_HOME=str(tmp_path / "home"))
    return q, env


def _run(q, env, *extra, **kw):
    return subprocess.run(
        [sys.executable, str(RUNNER), "run", "--queue", str(q), "--retry-wait", "0", *extra],
        env=env, capture_output=True, text=True, timeout=60, **kw,
    )


def _state(tmp_path):
    return json.loads((tmp_path / "home" / "queue" / "state.json").read_text())["jobs"]


def test_runs_in_order_and_retries_from_checkpoint(tmp_path):
    q, env = _setup(
        tmp_path,
        """
        [[job]]
        id = "a"
        cmd = "FAKE {runs}/a 5 3 0"
        [[job]]
        id = "b"
        cmd = "FAKE {runs}/b 2 0 0"
        """,
    )
    r = _run(q, env)
    assert r.returncode == 0, r.stderr
    st = _state(tmp_path)
    assert st["a"]["status"] == "done" and st["a"]["attempts"] == 2
    assert st["b"]["status"] == "done" and st["b"]["attempts"] == 1
    runs = tmp_path / "home" / "runs"
    # second start of "a" resumed at step 3 and got --resume
    assert (runs / "a" / "starts").read_text().split("\n")[:2] == ["0 True", "3 True"]
    assert st["a"]["finished"] <= st["b"]["finished"]


def test_failed_after_max_attempts_then_reset(tmp_path):
    q, env = _setup(
        tmp_path,
        """
        [defaults]
        max_attempts = 2
        [[job]]
        id = "bad"
        cmd = "exit 7"
        [[job]]
        id = "good"
        cmd = "FAKE {runs}/g 1 0 0"
        """,
    )
    r = _run(q, env, "--fail-on-failed")
    assert r.returncode == 1
    st = _state(tmp_path)
    assert st["bad"]["status"] == "failed" and st["bad"]["attempts"] == 2
    assert st["good"]["status"] == "done"
    subprocess.run([sys.executable, str(RUNNER), "reset", "--queue", str(q), "bad"], env=env, check=True)
    assert _state(tmp_path)["bad"] == {**_state(tmp_path)["bad"], "status": "pending", "attempts": 0}


def test_sigterm_leaves_job_pending_and_next_run_resumes(tmp_path):
    q, env = _setup(
        tmp_path,
        """
        [[job]]
        id = "long"
        cmd = "FAKE {runs}/l 200 0 0.05"
        """,
    )
    p = subprocess.Popen(
        [sys.executable, str(RUNNER), "run", "--queue", str(q)], env=env, stdout=subprocess.PIPE, text=True
    )
    ck = tmp_path / "home" / "runs" / "l" / "ckpt"
    for _ in range(200):
        if ck.exists() and int(ck.read_text() or 0) >= 5:
            break
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    p.wait(timeout=30)
    st = _state(tmp_path)["long"]
    assert st["status"] == "pending" and st["attempts"] == 0
    assert not (tmp_path / "home" / "runs" / "l" / "done").exists()
    r = _run(q, env)
    assert r.returncode == 0, r.stderr
    assert _state(tmp_path)["long"]["status"] == "done"
    starts = (tmp_path / "home" / "runs" / "l" / "starts").read_text().split()
    assert int(starts[2]) >= 5  # second start resumed past step 5


def test_stale_running_state_is_resumed(tmp_path):
    q, env = _setup(
        tmp_path,
        """
        [[job]]
        id = "x"
        cmd = "FAKE {runs}/x 1 0 0"
        """,
    )
    sp = tmp_path / "home" / "queue" / "state.json"
    sp.parent.mkdir(parents=True)
    sp.write_text(json.dumps({"jobs": {"x": {"status": "running", "attempts": 0, "history": []}}}))
    r = _run(q, env)
    assert r.returncode == 0
    st = _state(tmp_path)["x"]
    assert st["status"] == "done"
    assert st["history"][0]["event"].startswith("interrupted")


def test_second_runner_refuses_while_first_holds_lock(tmp_path):
    q, env = _setup(
        tmp_path,
        """
        [[job]]
        id = "slow"
        cmd = "FAKE {runs}/s 30 0 0.05"
        """,
    )
    p = subprocess.Popen([sys.executable, str(RUNNER), "run", "--queue", str(q)], env=env)
    try:
        time.sleep(0.5)
        r = _run(q, env)
        assert r.returncode != 0 and "another queue runner" in (r.stderr + r.stdout)
    finally:
        p.wait(timeout=30)


def test_data_placeholder_follows_scdg_data(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("queue_runner", RUNNER)
    qr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(qr)
    q = tmp_path / "q.toml"
    q.write_text('[[job]]\nid = "a"\ncmd = "echo {data} {repo} {runs}"\n')
    monkeypatch.setenv("SCDG_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("SCDG_DATA", raising=False)
    assert qr.load_queue(q)[0]["cmd"].split()[1] == str(tmp_path / "home" / "data")
    monkeypatch.setenv("SCDG_DATA", str(tmp_path / "checkout" / "data"))
    cmd = qr.load_queue(q)[0]["cmd"].split()
    assert cmd[1] == str(tmp_path / "checkout" / "data")
    assert cmd[2] == str(RUNNER.resolve().parents[1])
    assert cmd[3] == str(tmp_path / "home" / "runs")
