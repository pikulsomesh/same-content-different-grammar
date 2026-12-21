import importlib.util
import sys
from pathlib import Path

import pytest

# The analysis tests need the extras (pip install -e ".[analysis]"); without them this folder is skipped.
MISSING = [m for m in ("pandas", "scipy", "statsmodels", "matplotlib") if importlib.util.find_spec(m) is None]
if MISSING:
    collect_ignore_glob = ["test_*.py"]
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from scdg.analysis import fake

SMALL_LANGS = ["eng", "deu", "spa", "fra", "rus", "hin", "ben", "tam", "tel", "tur", "jpn", "kor", "fin", "hun", "cmn",
               "tha", "arb", "swh", "zul", "yor", "ind", "tgl", "pes", "heb", "epo", "mya", "hat"]


@pytest.fixture(scope="session")
def fake_tree(tmp_path_factory):
    """A small synthetic results tree: (results root, language table path, truth)."""
    base = tmp_path_factory.mktemp("fake")
    truth = fake.generate(base / "results", n_items=60, seeds=3, cf_seeds=5, n_checkpoints=10, langs=SMALL_LANGS, seed=1)
    return base / "results", base / "languages.csv", truth


@pytest.fixture(scope="session")
def loaded(fake_tree):
    from scdg.analysis.load import load_languages, load_results

    root, langs, _ = fake_tree
    return load_results(root), load_languages(langs)
