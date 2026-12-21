"""Expand a sweep stage into a GitHub Actions matrix, or one run's override JSON.

``python scripts/sweep/grid.py matrix stage1``  -> JSON ``{"include": [...]}`` for ``strategy.matrix``.
Each entry has ``run`` (stable short id), ``lang``, ``tokenizer``, ``seed``, ``scope`` and ``override``
(nested JSON for ``scdg.train --override``).

Shorthand keys: ``model.size: "LxW"`` sets ``n_layer=L``, ``n_embd=W`` and ``n_head=W/32`` (head width 32,
rounded down to a divisor of W; at least 2 heads). Every other key is a dotted path into the run config.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
from pathlib import Path

import yaml

STAGES = Path(__file__).with_name("stages.yaml")


def load_stage(name: str) -> dict:
    stages = yaml.safe_load(STAGES.read_text())
    if name not in stages:
        raise SystemExit(f"unknown stage {name!r}; known: {', '.join(stages)}")
    return stages[name]


def expand_size(spec: str) -> dict:
    n_layer, n_embd = (int(x) for x in spec.lower().split("x"))
    n_head = max(2, n_embd // 32)
    while n_embd % n_head:
        n_head -= 1
    return {"n_layer": n_layer, "n_embd": n_embd, "n_head": n_head}


def to_override(point: dict) -> dict:
    out: dict = {}
    for key, value in point.items():
        if key == "model.size":
            out.setdefault("model", {}).update(expand_size(value))
            continue
        node = out
        *parents, leaf = key.split(".")
        for p in parents:
            node = node.setdefault(p, {})
        node[leaf] = value
    return out


def points(stage: dict) -> list[dict]:
    """Full grid (``grid``) plus explicit points (``points``), each merged over ``fixed``."""
    fixed = stage.get("fixed", {})
    out = []
    grid = stage.get("grid", {})
    if grid:
        keys = list(grid)
        for values in itertools.product(*(grid[k] for k in keys)):
            out.append({**fixed, **dict(zip(keys, values))})
    for p in stage.get("points", []):
        out.append({**fixed, **p})
    return out


def run_id(point: dict) -> str:
    def short(k: str, v) -> str:
        leaf = k.split(".")[-1]
        return f"{leaf}{v}"

    label = "_".join(short(k, v) for k, v in sorted(point.items()))
    digest = hashlib.sha1(json.dumps(point, sort_keys=True).encode()).hexdigest()[:6]
    return f"{label}-{digest}" if len(label) < 80 else digest


def matrix(name: str) -> dict:
    stage = load_stage(name)
    include = []
    for point in points(stage):
        for tok in ([stage["tokenizer"]] if isinstance(stage["tokenizer"], str) else stage["tokenizer"]):
            for lang in stage["langs"]:
                for seed in stage.get("seeds", [0]):
                    include.append(
                        {
                            "run": run_id(point),
                            "lang": lang,
                            "tokenizer": tok,
                            "seed": seed,
                            "scope": stage.get("scope", "nt"),
                            "base": stage.get("base", "configs/bible.yaml"),
                            "override": json.dumps(to_override(point), sort_keys=True),
                            "point": json.dumps(point, sort_keys=True),
                        }
                    )
    if len(include) > 256:
        raise SystemExit(f"{name}: {len(include)} jobs exceeds the 256-job matrix limit")
    return {"include": include}


if __name__ == "__main__":
    cmd, name = sys.argv[1], sys.argv[2]
    if cmd == "matrix":
        print(json.dumps(matrix(name)))
    elif cmd == "parallel":
        print(load_stage(name).get("parallel", 12))
    elif cmd == "scope":
        print(load_stage(name).get("scope", "nt"))
    elif cmd == "count":
        print(len(matrix(name)["include"]))
    else:
        raise SystemExit("usage: grid.py {matrix,count,scope,parallel} STAGE")
