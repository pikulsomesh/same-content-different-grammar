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
