"""Consistency checks for the committed typology tables (no network needed)."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "typology"


def read(name):
    with open(ROOT / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_fifty_unique_languages():
    langs = read("config/languages.csv")
    assert len(langs) == 50
    assert len({r["lang"] for r in langs}) == 50
    assert len({r["glottocode"] for r in langs}) == 50


def test_tables_cover_config():
    ids = {r["lang"] for r in read("config/languages.csv")}
    for name in ["data/features_wide.csv", "data/byte_premium.csv", "data/brief_evidence.csv"]:
        assert {r["lang"] for r in read(name)} == ids, name


def test_every_language_has_byte_premium():
    for r in read("data/byte_premium.csv"):
        assert float(r["byte_premium"]) > 0, r["lang"]


def test_wals_rows_cite_chapter_and_source_language():
    for r in read("data/wals_values.csv"):
        assert r["chapter"] and r["feature"].startswith(r["chapter"])
        assert r["wals_language"]


def test_coded_values_have_sources():
    rows = read("data/features_coded.csv")
    assert len(rows) == 50
    for r in rows:
        for var in ["word_order", "gender", "case", "alignment", "pro_drop", "script_type"]:
            assert bool(r[var]) == bool(r[f"{var}_source"]), (r["lang"], var)


def test_overrides_reference_known_languages():
    ids = {r["lang"] for r in read("config/languages.csv")}
    for r in read("config/overrides.csv"):
        assert r["lang"] in ids


def test_matches_bible_selection():
    import pytest

    sel = ROOT.parent / "data" / "bible" / "selection.csv"
    if not sel.exists():
        pytest.skip("data/bible/selection.csv not on this branch")
    with open(sel, newline="", encoding="utf-8") as f:
        bible = {r["lang"]: r for r in csv.DictReader(f)}
    typ = {r["lang"]: r for r in read("config/languages.csv")}
    assert set(typ) == set(bible)
    for lang, r in typ.items():
        # eBible labels the Azerbaijani text azb, but it is North Azerbaijani (azj)
        if lang != "azj":
            assert r["text_iso639_3"] == bible[lang]["text_iso639_3"], lang


def test_morph_type_and_presence_complete():
    allowed = {"agglutinative", "fusional", "isolating", "root-and-pattern", "other"}
    for r in read("data/features_coded.csv"):
        assert r["morph_type_prereg"] in allowed, r["lang"]
        assert r["gender_present"] in ("yes", "no"), r["lang"]
        assert r["case_present"] in ("yes", "no"), r["lang"]
