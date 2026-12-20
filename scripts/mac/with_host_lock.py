#!/usr/bin/env python3
"""Run a command while holding the Mac Mini's machine-wide GPU/memory lock.

Use it in the *other* project's self-hosted workflows (e.g. the Lean project) around
memory-heavy steps, so they never run at the same time as a training job from this
repository's queue runner, which takes the same lock for each job:

    python3 scripts/mac/with_host_lock.py -- lake build

Works with macOS's built-in Python 3.9; standard library only. The lock is released
when the command exits, however it exits.
"""

import argparse
import fcntl
import subprocess
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--lock", default="/Users/Shared/gpu-jobs.lock")
ap.add_argument("cmd", nargs=argparse.REMAINDER)
a = ap.parse_args()
cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
if not cmd:
    ap.error("give a command after --")
with open(a.lock, "a+") as fh:
    t0 = time.time()
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"waiting for {a.lock} (a training job holds it)", flush=True)
        fcntl.flock(fh, fcntl.LOCK_EX)
        print(f"got the lock after {time.time() - t0:.0f}s", flush=True)
    sys.exit(subprocess.call(cmd))
