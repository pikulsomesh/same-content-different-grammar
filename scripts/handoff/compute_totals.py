#!/usr/bin/env python3
"""Measured compute totals from GitHub Actions job timings (for the paper's reproducibility appendix).

    python scripts/handoff/compute_totals.py --out results/compute_totals.json

Sums wall-clock job durations (started_at -> completed_at) of every job of every run of the training
workflows (train-matrix.yml on hosted runners or the Mac Mini, mac-queue.yml on the Mac Mini), grouped by
arm (first word of the job name), runner kind and job conclusion. Needs `gh` with read access. Job timings are
wall clock, including setup and data restore; they are not CPU time. Cancelled jobs are reported but left out
of the headline totals, because their start time can include time queued for a runner. Jobs still running are
skipped.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from collections import defaultdict
from datetime import datetime

REPO = "pikulsomesh/same-content-different-grammar"


def gh(path: str, tries: int = 5):
    for i in range(tries):
        p = subprocess.run(["gh", "api", path], capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"gh api {path} failed: {p.stderr[:300]}")


def runs(workflow: str):
    page = 1
    while True:
        d = gh(f"repos/{REPO}/actions/workflows/{workflow}/runs?per_page=100&page={page}")
        if not d["workflow_runs"]:
            return
        yield from d["workflow_runs"]
        page += 1


def jobs(run_id: int):
    page = 1
    while True:
        d = gh(f"repos/{REPO}/actions/runs/{run_id}/jobs?filter=all&per_page=100&page={page}")
        if not d["jobs"]:
            return
        yield from d["jobs"]
        if len(d["jobs"]) < 100:
            return
        page += 1


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    tot = defaultdict(lambda: {"jobs": 0, "hours": 0.0})
    n_runs = 0
    for wf in ("train-matrix.yml", "mac-queue.yml"):
        for r in runs(wf):
            n_runs += 1
            for j in jobs(r["id"]):
                if not j.get("started_at") or not j.get("completed_at"):
                    continue
                h = (ts(j["completed_at"]) - ts(j["started_at"])).total_seconds() / 3600
                if h <= 0:
                    continue
                labels = j.get("labels") or []
                kind = "mac-mini" if ("mac-mini" in labels or "self-hosted" in labels or wf == "mac-queue.yml") else "hosted"
                name = j.get("name") or ""
                arm = "plan/collect" if name.split(" ")[0] in ("plan", "collect", "chain", "dispatch") else name.split(" ")[0]
                arm = arm if wf == "train-matrix.yml" else "mac-queue"
                key = f"{wf}|{kind}|{arm}|{j.get('conclusion')}"
                tot[key]["jobs"] += 1
                tot[key]["hours"] += h
    out = {"workflow_runs": n_runs, "groups": {k: {"jobs": v["jobs"], "hours": round(v["hours"], 2)} for k, v in sorted(tot.items())}}
    by_kind = defaultdict(float)
    for k, v in tot.items():
        by_kind[k.split("|")[1]] += v["hours"]
    out["hours_by_runner_kind"] = {k: round(v, 1) for k, v in by_kind.items()}
    # Cancelled jobs are left out of the headline: their started_at can include time spent queued for a runner.
    ran = defaultdict(float)
    for k, v in tot.items():
        if k.split("|")[3] != "cancelled":
            ran[k.split("|")[1]] += v["hours"]
    out["hours_by_runner_kind_excluding_cancelled"] = {k: round(v, 1) for k, v in ran.items()}
    s = json.dumps(out, indent=1)
    if a.out:
        open(a.out, "w").write(s + "\n")
    print(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
