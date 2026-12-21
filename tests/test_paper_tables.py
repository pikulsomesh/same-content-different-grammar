"""paper/scripts/make_tables.py builds every appendix table from the repository's data files."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("pandas")

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("make_tables", ROOT / "paper" / "scripts" / "make_tables.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_tables_build(tmp_path, monkeypatch):
    mt = _load()
    monkeypatch.setattr(mt, "OUT", tmp_path)
    assert mt.main() == 0
    rows = lambda name: [l for l in (tmp_path / name).read_text().splitlines() if l.endswith(r"\\")]  # noqa: E731
    langs = rows("languages.tex")
    assert len(langs) == 50 and len(rows("data_sources.tex")) == 50
    assert all(l.count("&") == 10 for l in langs)
    assert not any("nan" in l for l in langs)
    cf = rows("cf_examples.tex")
    assert any("tur-cf-\\allowbreak{}fusionalize" in l and "H2b" in l for l in cf)
    assert any("localshuffle" in l for l in cf)
    # Hindi is shown romanized with LaTeX accents, never raw Devanagari or ISO 15919 code points
    assert not any(ch in l for l in cf for ch in "राāīś")

