"""Deterministic toy parallel corpus for tests and CI smoke runs (no real data needed).

The same random "content" (agent, verb, object) is realized in two toy grammars: an SVO language in
Latin script and an SOV language in Devanagari (exercising combining vowel signs). Held-out lines are
parallel, as in the real Bible split.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

AGENTS = [("the farmer", "किसान"), ("a child", "बच्चा"), ("the king", "राजा"), ("my sister", "मेरी बहन")]
VERBS = [("sees", "देखता है"), ("carries", "उठाता है"), ("finds", "ढूँढता है"), ("sells", "बेचता है")]
OBJECTS = [("the bread", "रोटी"), ("three stones", "तीन पत्थर"), ("a lamp", "दीया"), ("the water", "पानी")]
PLACES = [("in the field", "खेत में"), ("at the market", "बाज़ार में"), ("by the river", "नदी के पास")]


def sentences(n: int, seed: int = 0) -> tuple[list[str], list[str]]:
    rng = np.random.default_rng(seed)
    svo, sov = [], []
    for _ in range(n):
        parts = [rng.integers(len(x)) for x in (AGENTS, VERBS, OBJECTS, PLACES)]
        (a, va), (v, vv), (o, vo), (p, vp) = (
            AGENTS[parts[0]], VERBS[parts[1]], OBJECTS[parts[2]], PLACES[parts[3]],
        )
        k = int(rng.integers(1, 3))
        svo.append(" ".join([f"{a} {v} {o} {p}."] * k).capitalize())
        sov.append(" ".join([f"{va} {vp} {vo} {vv}।"] * k))
    return svo, sov


def write_toy_corpus(root: str | Path, n_train: int = 400, n_test: int = 40) -> dict[str, Path]:
    root = Path(root)
    tr = sentences(n_train, seed=1)
    te = sentences(n_test, seed=2)
    dirs = {}
    for li, lang in enumerate(["toy_svo", "toy_sov"]):
        d = root / lang
        d.mkdir(parents=True, exist_ok=True)
        (d / "train.txt").write_text("\n".join(tr[li]) + "\n", encoding="utf-8")
        (d / "test.txt").write_text("\n".join(te[li]) + "\n", encoding="utf-8")
        (d / "test_ids.txt").write_text("\n".join(f"TOY.{i}" for i in range(n_test)) + "\n")
        dirs[lang] = d
    return dirs
