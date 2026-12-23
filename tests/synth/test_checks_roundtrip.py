import copy

from scdg.synth import languages as L
from scdg.synth.checks import check_text, count_sentences, leakage, sample_text_in_script, script_share
from scdg.synth.roundtrip import compare


def test_script_share():
    assert script_share("नमस्ते दुनिया", "Deva") == 1.0
    assert script_share("日本語のテキスト", "Jpan") == 1.0
    assert script_share("한국어 文字", "Kore") == 1.0
    assert script_share("Tiếng Việt", "Latn") == 1.0
    assert script_share("hello नमस्ते", "Deva") < 0.6


def test_sentences_and_leaks():
    assert count_sentences("One. Two? Three!") == 3
    assert count_sentences("你好。我很好。") == 2
    assert count_sentences("ကျွန်တော်။ ခင်ဗျား။") == 2
    assert leakage("NAME_2 met E1 about C1571") == ["name_slot", "entity_or_event_id", "concept_id"]
    assert leakage("A normal sentence about 3 eggs.") == []


def test_every_language_has_a_working_script_check():
    for lang in L.LANGUAGES.values():
        t = sample_text_in_script(lang.script, 8, "t")
        assert check_text(t, lang, 8).passed, lang.key


def test_check_flags_wrong_script_and_mixed_english():
    hin = L.get("hin")
    r = check_text("This is English. Not Hindi at all. Really.", hin, 3)
    assert not r.script_ok and not r.passed
    r = check_text("NAME_1 बाज़ार गई। उसने फल बेचे। फिर लौटी।", hin, 3)
    assert "leak: name_slot" in r.problems


def test_byte_premium_check():
    eng = L.get("eng")
    r = check_text("One. Two. Three.", eng, 3, english_bytes=16, byte_premium=1.0)
    assert r.byte_ratio_ok
    r = check_text("One. Two. Three.", eng, 3, english_bytes=16, byte_premium=3.0)
    assert not r.byte_ratio_ok


def test_roundtrip_perfect_and_degraded(example_spec):
    ext = {"entities": example_spec["entities"], "events": example_spec["events"],
           "relations": example_spec["relations"], "event_order": ["V1", "V2", "V3"]}
    assert compare(example_spec, ext)["overall"] == 1.0

    # renumbered ids and real names instead of slots must not matter
    ren = copy.deepcopy(ext)
    for e in ren["entities"]:
        e.pop("name", None)
    assert compare(example_spec, ren)["overall"] == 1.0

    drop = copy.deepcopy(ext)
    drop["events"] = drop["events"][:2]
    drop["event_order"] = ["V1", "V2"]
    s = compare(example_spec, drop)
    assert s["predicates"] < 1 and s["relations"] == 0 and s["overall"] < 0.9

    rev = copy.deepcopy(ext)
    rev["event_order"] = ["V3", "V2", "V1"]
    assert compare(example_spec, rev)["order"] == 0.0

    tense = copy.deepcopy(ext)
    for v in tense["events"]:
        v["time"] = "present"
    assert compare(example_spec, tense)["time"] == 0.0

    assert compare(example_spec, {})["overall"] < 0.3


def test_language_table_matches_typology_config():
    import csv
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "typology" / "config" / "languages.csv"
    if not path.exists():
        import pytest

        pytest.skip("typology table not present")
    rows = {r["lang"]: r for r in csv.DictReader(open(path, encoding="utf-8"))}
    assert set(rows) == set(L.LANGUAGES)
    for k, lang in L.LANGUAGES.items():
        assert rows[k]["iso15924"] == lang.script, k
        assert set(L.BAKEOFF_LANGUAGES) <= set(rows)


def test_sentence_check_can_be_disabled():
    eng = L.get("eng")
    text = "Ana met Ben. They walked home."
    assert not check_text(text, eng, 12).passed
    r = check_text(text, eng, 12, check_sentences=False)
    assert r.passed and r.sentences == 2
