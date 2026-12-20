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
