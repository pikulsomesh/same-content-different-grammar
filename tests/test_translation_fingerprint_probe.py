"""Checks for the exploratory translation-fingerprint probe (scripts/translation_fingerprint_probe.py)."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("translation_fingerprint_probe",
                                              ROOT / "scripts" / "translation_fingerprint_probe.py")
tfp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tfp)


def test_fingerprint_removes_level_and_content():
    rng = np.random.default_rng(0)
    content = rng.normal(0, 1, 500)
    own = rng.normal(0, 0.3, 500)
    f = tfp.fingerprint(3.0 + content + own, content + 7.0)
    assert f.mean() == pytest.approx(0, abs=1e-12)
    assert np.allclose(f, own - own.mean())


def test_reliability_spearman_brown():
    rng = np.random.default_rng(1)
    signal = rng.normal(0, 1, 2000)
    seeds = signal + rng.normal(0, 1, (3, 2000))  # single-seed r = 0.5 -> 3-seed reliability 0.75
    assert tfp.reliability(seeds) == pytest.approx(0.75, abs=0.03)
    assert np.isnan(tfp.reliability(seeds[:1]))


def test_shared_component_sets_correlation():
    rng = np.random.default_rng(2)
    common = rng.normal(0, 1, 3000)
    a = common + rng.normal(0, 2, 3000)
    b = common + rng.normal(0, 2, 3000)
    assert tfp.corr(a, b) == pytest.approx(0.2, abs=0.04)  # share of fingerprint variance that is common
    lo, hi = tfp.boot_corr(a, b, rng)
    assert lo < tfp.corr(a, b) < hi


@pytest.mark.skipif(not (tfp.RES / "bible-xt").exists(), reason="no committed G3 translation results")
def test_runs_on_committed_results(tmp_path):
    res = tfp.main(["--json", str(tmp_path / "out.json")])
    bpe = res["bpe"]
    assert bpe["n_verses"] > 600
    assert all(-1 <= it["r"] <= 1 for it in bpe["translation"] + bpe["script"])
