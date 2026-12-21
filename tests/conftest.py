from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


import pytest


@pytest.fixture(autouse=True)
def _allow_untagged_test_split(monkeypatch):
    # Unit tests score toy "test" splits; the prereg-v1 guard in scdg.train is for real data.
    monkeypatch.setenv("SCDG_ALLOW_UNTAGGED_TEST", "1")
