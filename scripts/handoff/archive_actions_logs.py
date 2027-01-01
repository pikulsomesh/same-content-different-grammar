#!/usr/bin/env python3
"""Archive GitHub Actions run details and job logs for the study's workflows (logs expire after 90 days).

    python scripts/handoff/archive_actions_logs.py --out DIR [--workflows train-matrix.yml,mac-queue.yml]

Writes DIR/runs.csv (one row per workflow run), DIR/jobs.csv (one row per job, with runner and timings) and
DIR/logs/<workflow>/<run_id>/<job_id>.log.gz. Resumable: jobs whose log file exists are skipped. Uses `gh api`.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = "pikulsomesh/same-content-different-grammar"
DEFAULT = ("train-matrix.yml,mac-queue.yml,un-counterfactual.yml,un-data.yml,opensubs-data.yml,sweep.yml,"
           "ngram-baseline.yml,tur-fusion.yml,naturalness.yml,cf-verse-flags.yml,cf-parser-check.yml,"
           "un-cf-handcheck.yml,eval-data.yml,mac-bench.yml")


_ESC = None


def _escape_flag() -> list[str]:
    """Newer gh (2.10x) refuses to print responses with terminal escape codes (coloured job logs) unless told."""
    global _ESC
    if _ESC is None:
        h = subprocess.run(["gh", "api", "--help"], capture_output=True, text=True).stdout
        _ESC = ["--allow-escape-sequences"] if "--allow-escape-sequences" in h else []
    return _ESC


def api(path: str, raw: bool = False):
    for attempt in range(5):
        p = subprocess.run(["gh", "api", *(_escape_flag() if raw else []), path], capture_output=True)
        if p.returncode == 0:
            return p.stdout if raw else json.loads(p.stdout)
        err = p.stderr.decode(errors="replace")
        if "404" in err or "410" in err or "Gone" in err:
            return None
        time.sleep(5 * (attempt + 1))
    print(f"giving up on {path}: {err[:200]}", file=sys.stderr)
    return None


def pages(path: str, key: str):
    page = 1
    while True:
        d = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        items = (d or {}).get(key) or []
        yield from items
        if len(items) < 100:
            return
        page += 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workflows", default=DEFAULT)
    ap.add_argument("--no-logs", action="store_true")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    run_rows, job_rows = [], []
    for wf in a.workflows.split(","):
        runs = list(pages(f"repos/{REPO}/actions/workflows/{wf}/runs", "workflow_runs"))
        print(f"{wf}: {len(runs)} runs", flush=True)
        for r in runs:
            run_rows.append(dict(workflow=wf, run_id=r["id"], title=r.get("display_title"), event=r.get("event"),
                                 status=r.get("status"), conclusion=r.get("conclusion"), created=r.get("created_at"),
                                 updated=r.get("updated_at"), head_branch=r.get("head_branch"), head_sha=r.get("head_sha"),
                                 url=r.get("html_url")))
            for j in pages(f"repos/{REPO}/actions/runs/{r['id']}/jobs?filter=all", "jobs"):
                job_rows.append(dict(workflow=wf, run_id=r["id"], job_id=j["id"], name=j.get("name"),
                                     status=j.get("status"), conclusion=j.get("conclusion"), started=j.get("started_at"),
                                     completed=j.get("completed_at"), runner=j.get("runner_name"),
                                     labels=";".join(j.get("labels") or [])))
                if a.no_logs or j.get("status") != "completed":
                    continue
                f = a.out / "logs" / wf.removesuffix(".yml") / str(r["id"]) / f"{j['id']}.log.gz"
                if f.exists():
                    continue
                log = api(f"repos/{REPO}/actions/jobs/{j['id']}/logs", raw=True)
                if log:
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(gzip.compress(log))
    for name, rows in (("runs.csv", run_rows), ("jobs.csv", job_rows)):
        if rows:
            with open(a.out / name, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
    print(f"{len(run_rows)} runs, {len(job_rows)} jobs", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
