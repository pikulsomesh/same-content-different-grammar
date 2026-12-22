"""Checks for the exploratory content-share probe (scripts/content_share_probe.py)."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("content_share_probe", ROOT / "scripts" / "content_share_probe.py")
csp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(csp)


def test_decompose_recovers_planted_shares():
    rng = np.random.default_rng(0)
    L, V = 40, 600
    lang = rng.normal(0, 0.2, (L, 1))
    verse = rng.normal(0, 1.0, (1, V))
    inter = rng.normal(0, 0.4, (L, V))
    d = csp.decompose(lang + verse + inter)
    assert abs(d["verse"] + d["language"] + d["interaction"] - 1) < 1e-9
    tot = 0.04 + 1.0 + 0.16
    assert d["verse"] == pytest.approx(1.0 / tot, abs=0.03)
    assert d["interaction"] == pytest.approx(0.16 / tot, abs=0.02)


def test_within_lang_r2_is_one_for_exact_predictor():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(5, 50))
    y = 2 * x
    y = y - y.mean(1, keepdims=True)
    assert csp.within_lang_r2(y, [x]) == pytest.approx(1.0)


@pytest.mark.skipif(not (csp.RES / "bible" / "eng" / "bpe").exists(), reason="no committed Bible results")
def test_runs_on_committed_results(tmp_path):
    res = csp.main(["--json", str(tmp_path / "out.json")])
    b = res["B"]
    assert abs(b["verse"] + b["language"] + b["interaction"] - 1) < 1e-9
    assert (tmp_path / "out.json").exists()
