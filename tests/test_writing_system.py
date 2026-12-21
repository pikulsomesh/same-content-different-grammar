import csv
import math
from pathlib import Path

from scdg.writing_system import graphemes, language_row, writing_stats

ROOT = Path(__file__).resolve().parents[1]


def _rows(path):
    with open(ROOT / path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_graphemes_attach_marks_and_fold_case():
    assert graphemes("Ab, c!") == ["a", "b", "c"]
    # Devanagari: consonant + vowel sign is one grapheme; a conjunct (with virama) is two.
    assert graphemes("कि क्ष") == ["कि", "क्", "ष"]
    # Vocalized Arabic: letter + harakat is one grapheme.
    assert graphemes("بِسْمِ") == ["بِ", "سْ", "مِ"]
    # Decomposed input comes out NFC.
    assert graphemes("e\u0301") == ["\u00e9"]


def test_writing_stats_inventories_and_bytes():
    s = writing_stats(["ab ab ab", "ab ab"], min_count=5)
    assert s["grapheme_inventory"] == 2 and s["letter_inventory"] == 2
    assert s["bytes_per_char"] == 1.0
    assert math.isclose(s["space_rate"], 3 / 10)
    hangul = writing_stats(["한국 " * 5], min_count=5)
    assert hangul["grapheme_inventory"] == 2  # two syllable blocks
    # NFD jamo: initial ㅎ ㄱ, vowels ㅏ ㅜ, finals ㄴ ㄱ (final ㄱ is its own code point).
    assert hangul["letter_inventory_nfd"] == 6
    assert hangul["bytes_per_grapheme"] == 3.0


def test_language_row_space_and_vowel_pointing():
    r = language_row(["บทนี้ไม่มีช่องว่าง"] * 3, "abugida", min_count=1)
    assert r["space_separated"] == 0 and r["vowel_pointing"] == ""
    r = language_row(["بِسْمِ اللهِ"] * 3, "abjad", min_count=1)
    assert r["space_separated"] == 1 and r["vowel_pointing"] == 1


def test_config_covers_sample_and_matches_coded_script_type():
    cfg = {r["lang"]: r for r in _rows("typology/config/writing_system.csv")}
    sample = [r["lang"] for r in _rows("data/bible/selection.csv")]
    extras = [r["lang"] for r in _rows("data/bible/extras.csv")]
    assert set(cfg) == set(sample) | set(extras)
    coded = {r["lang"]: r["script_type"] for r in _rows("typology/data/features_coded.csv")}
    for lang in sample:
        assert cfg[lang]["script_type"] == coded[lang], lang
    allowed = {"alphabet", "abjad", "abugida", "logographic", "syllabary", "mixed"}
    assert {r["script_type"] for r in cfg.values()} <= allowed
    for r in cfg.values():
        assert r["script_type_source"].strip(), r["lang"]


def test_built_table_matches_config():
    cfg = _rows("typology/config/writing_system.csv")
    out = _rows("typology/data/writing_system.csv")
    assert [r["lang"] for r in out] == [r["lang"] for r in cfg]
    for r in out:
        assert int(r["grapheme_inventory"]) >= int(r["grapheme_inventory_90"]) > 0
        assert r["space_separated"] in {"0", "1"}
        assert float(r["bytes_per_char"]) >= 1.0
