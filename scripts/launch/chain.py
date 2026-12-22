"""Build the workflow_dispatch payload that resumes a train-matrix run's unfinished jobs.

Usage: chain.py <arm> <run_id> <artifact-names-file>   (reads INPUTS, the dispatch inputs as JSON)

A job that hits the training time limit uploads ``ckpt-<arm>-<lang>-<tokenizer>-seed<k>``. The collect
job calls this script and, if any such artifact exists, re-dispatches train-matrix with the same inputs
plus ``resume_from_run`` = this run, ``runs`` = just those runs and ``chain_depth`` + 1. Exit 1 = nothing
to chain.
"""
from __future__ import annotations

import json
import os
import re
import sys


def unfinished(arm: str, names: list[str]) -> list[str]:
    out = []
    pre = f"ckpt-{arm}-"
    for n in names:
        n = n.strip()
        if not n.startswith(pre):
            continue
        m = re.fullmatch(r"(.+)-(bpe|byte)-seed(\d+)", n[len(pre):])
        if m:
            out.append(f"{m.group(1)}|{m.group(2)}|{m.group(3)}")
    return sorted(set(out))


def payload(inputs: dict, run_id: str, runs: list[str]) -> dict:
    new = {k: ("true" if v is True else "false" if v is False else str(v)) for k, v in inputs.items() if v is not None}
    new["resume_from_run"] = str(run_id)
    new["runs"] = ",".join(runs)
    new["chain_depth"] = str(int(inputs.get("chain_depth") or 0) + 1)
    return {"ref": os.environ.get("CHAIN_REF", "main"), "inputs": new}


def main(argv=None):
    arm, run_id, path = (argv or sys.argv[1:])[:3]
    runs = unfinished(arm, open(path).read().split())
    if not runs:
        print("nothing to chain", file=sys.stderr)
        return 1
    print(json.dumps(payload(json.loads(os.environ["INPUTS"]), run_id, runs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
