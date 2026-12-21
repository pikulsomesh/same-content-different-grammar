import pytest

from scdg.counterfactual.script import ipa, romanize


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
    assert romanize("यीशु ने कहा, २३ बार। Amen") == "yīśu nē kahā, 23 bāra. Amen"
    assert ipa("२३।") == "23."


def test_script_transforms_are_deterministic_and_total():
    text = "आदि में परमेश्वर ने आकाश और पृथ्वी की सृष्टि की।"
    assert romanize(text) == romanize(text)
    for out in (romanize(text), ipa(text)):
        assert not any("\u0900" <= c <= "\u097f" for c in out)


def test_vi_strip_tones_keeps_vowel_quality():
    from scdg.counterfactual.script import vi_strip_tones

    assert vi_strip_tones("Ban đầu Đức Chúa Trời dựng nên trời đất.") == "Ban đâu Đưc Chua Trơi dưng nên trơi đât."
    assert vi_strip_tones("ă â ê ô ơ ư đ") == "ă â ê ô ơ ư đ"


@pytest.mark.parametrize("arabic,latin", [
    ("مُحَمَّد", "muḥammad"),                # shadda doubles before the vowel
    ("السَّمَاوَاتِ", "ālssamaāwaāti"),     # letter by letter: fatha + alif -> "aā"
    ("في البدء", "fy ālbdʾ"),               # unvowelled text stays consonantal
    ("مدينة، ١٢؟", "mdynẗ, 12?"),           # ta marbuta, Arabic punctuation and digits
])
def test_ar_romanize(arabic, latin):
    from scdg.counterfactual.script import ar_romanize

    assert ar_romanize(arabic) == latin


def test_text_only_variants_build(tmp_path):
    from scdg.counterfactual.textvariants import build

    src = tmp_path / "vie"
    src.mkdir()
    (src / "train.txt").write_text("Ban đầu\nĐức Chúa Trời\n", encoding="utf-8")
    (src / "test.txt").write_text("dựng nên\n", encoding="utf-8")
    (src / "test_ids.txt").write_text("GEN 1:1\n")
    stats = build("vie", src, tmp_path)
    assert (tmp_path / "vie-cf-notone" / "train.txt").read_text(encoding="utf-8") == "Ban đâu\nĐưc Chua Trơi\n"
    assert stats["notone"]["splits"]["train"]["lines_changed"] == 2
    assert (tmp_path / "vie-cf-notone" / "test_ids.txt").read_text() == "GEN 1:1\n"
