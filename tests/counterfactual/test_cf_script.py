import pytest

import unicodedata

from scdg.counterfactual.script import deromanize, ipa, romanize


@pytest.mark.parametrize("deva,iso", [
    ("परमेश्वर", "paramēśvara"),
    ("पृथ्वी", "pr̥thvī"),
    ("में", "mēṁ"),
    ("गाँव", "gām̐va"),
    ("क़लम", "qalama"),
    ("हिंदी", "hiṁdī"),
])
def test_romanize(deva, iso):
    assert romanize(deva) == iso


@pytest.mark.parametrize("deva,phon", [
    ("कमल", "kəməl"),        # final schwa deleted, medial kept (no V C _ C V)
    ("समझना", "səməd͡ʒʱnaː"),  # medial schwa deleted before n-aa
    ("परमेश्वर", "pərmeːʃʋər"),
    ("बोलते", "boːlt̪eː"),
    ("न", "nə"),             # monosyllable keeps its schwa
    ("संत", "sən̪t̪"),          # anusvara before a dental stop -> dental nasal
    ("गाँव", "ɡaː̃ʋ"),         # candrabindu -> nasalized vowel
])
def test_ipa(deva, phon):
    assert ipa(deva) == phon


def test_punctuation_digits_and_latin_pass_through():
    # the danda gets its own symbol and Devanagari digits stay: ASCII "." and digits occur in the text too
    assert romanize("यीशु ने कहा, २३ बार। Amen") == "yīśu nē kahā, २३ bāra| Amen"
    assert ipa("२३।") == "23."


# pairs that used to romanize identically (hiatus, bare consonant + h or vowel, danda, digits, joiners)
COLLIDING = [("कउआ", "कौआ"), ("कइ", "कै"), ("क्ह", "ख"), ("।", "॥", "."), ("१", "1"), ("क्अ", "क"),
             ("क्ऋ", "कृ"), ("ड़्ह", "ढ़"), ("क्\u200dष", "क्ष"), ("क\u200cष", "कष"), ("आ्", "आ"), ("ब़", "ब")]


@pytest.mark.parametrize("group", COLLIDING)
def test_romanize_is_injective(group):
    outs = [romanize(unicodedata.normalize("NFC", x)) for x in group]
    assert len(set(outs)) == len(group), outs
    for x, out in zip(group, outs):
        assert deromanize(out) == unicodedata.normalize("NFC", x)


@pytest.mark.parametrize("deva,iso", [("कउआ", "kaüā"), ("कइ", "kaï"), ("कै", "kai"), ("क्ह", "k:ha"), ("ख", "kha")])
def test_romanize_iso_15919_hiatus_and_separator(deva, iso):
    assert romanize(deva) == iso


def test_deromanize_round_trips_fixture_text():
    from conftest import FIXTURES

    from scdg.counterfactual import read_conllu

    texts = [s.meta["text"] for s in read_conllu(FIXTURES / "hin.conllu")]
    texts += ["आदि में परमेश्वर ने आकाश और पृथ्वी की सृष्टि की।", "यीशु ने कहा: २३ बार॥ 12.", "क़लम ज़्\u200dयादा"]
    texts += [x for group in COLLIDING for x in group]
    for t in texts:
        t = unicodedata.normalize("NFC", t)
        assert deromanize(romanize(t)) == t


def test_script_transforms_are_deterministic_and_total():
    text = "आदि में परमेश्वर ने आकाश और पृथ्वी की सृष्टि की।"
    assert romanize(text) == romanize(text)
    for out in (romanize(text), ipa(text)):
        assert not any("\u0900" <= c <= "\u097f" for c in out)


def test_vi_strip_tones_keeps_vowel_quality():
    from scdg.counterfactual.script import vi_strip_tones

    assert vi_strip_tones("Ban đầu Đức Chúa Trời dựng nên trời đất.") == "Ban đâu Đưc Chua Trơi dưng nên trơi đât."
    assert vi_strip_tones("ă â ê ô ơ ư đ") == "ă â ê ô ơ ư đ"


def test_text_only_variants_build(tmp_path):
    from scdg.counterfactual.textvariants import build

    src = tmp_path / "vie"
    src.mkdir()
    (src / "train.txt").write_text("Ban đầu\nĐức Chúa Trời\n", encoding="utf-8")
    (src / "dev.txt").write_text("trời đất\n", encoding="utf-8")
    (src / "test.txt").write_text("dựng nên\n", encoding="utf-8")
    (src / "dev_ids.txt").write_text("JUD 1:1\n")
    (src / "test_ids.txt").write_text("GEN 1:1\n")
    stats = build("vie", src, tmp_path)
    assert (tmp_path / "vie-cf-notone" / "train.txt").read_text(encoding="utf-8") == "Ban đâu\nĐưc Chua Trơi\n"
    assert stats["notone"]["splits"]["train"]["lines_changed"] == 2
    assert (tmp_path / "vie-cf-notone" / "test_ids.txt").read_text() == "GEN 1:1\n"
    assert (tmp_path / "vie-cf-notone" / "dev.txt").read_text(encoding="utf-8") == "trơi đât\n"
    assert (tmp_path / "vie-cf-notone" / "dev_ids.txt").read_text() == "JUD 1:1\n"
