"""The Arabic romanization must be one-to-one and invert exactly."""

import unicodedata

import pytest

from scdg.arabic_translit import INVERSE, OUTPUT_CHARS, TABLE, check_dirs, deromanize, romanize
from scdg.tokenizers import PRETOKENIZE_PATTERN

# Fully vowelled Arabic (as in the Bible edition), with hamza seats, madda, shadda, sukun,
# tanwin, ta marbuta, alif maqsura, Arabic punctuation and guillemets.
GAL_1_1 = ("مِنْ بُولُسَ، وَهُوَ رَسُولٌ، لَا مِنْ قِبَلِ النَّاسِ وَلا بِسُلْطَةِ إِنْسَانٍ، "
           "بَلْ بِسُلْطَةِ يَسُوعَ الْمَسِيحِ وَاللهِ الآبِ الَّذِي أَقَامَهُ مِنْ بَيْنِ الأَمْوَاتِ.")


@pytest.mark.parametrize("arabic,latin", [
    ("مُحَمَّدٌ", "muḥamaːdú"),             # shadda is a mark, not a doubled letter (NFC stores fatha first)
    ("مَدَدْتُ", "madadᵒtu"),               # a real double consonant stays distinct from shadda
    ("أَنْ", "âanᵒ"), ("أَن", "âan"),        # sukun is kept: the two spellings stay distinct
    ("إِلَى", "ạilaỳ"), ("سَمَاءٌ", "samaāʾú"), ("مَسْؤُولٌ", "masᵒŵuwlú"), ("شَيْئًا", "šayᵒŷáā"),
    ("الآنَ", "ālãna"), ("مَدِينَةٌ؟ ١٢؛", "madiynaẗú? 12;"),
    ("«قَالَ:»", "«qaāla:»"),
])
def test_examples(arabic, latin):
    assert romanize(unicodedata.normalize("NFC", arabic)) == latin


def test_table_is_one_to_one_single_nfc_letters():
    assert len(INVERSE) == len(TABLE)
    for src, dst in TABLE.items():
        assert len(src) == len(dst) == 1
        assert unicodedata.normalize("NFC", dst) == dst
        if not (dst.isdigit() or dst in ",;?"):
            assert unicodedata.category(dst)[0] == "L", dst  # word stays one pre-token


def test_round_trip_and_no_arabic_left():
    out = romanize(GAL_1_1)
    assert deromanize(out) == GAL_1_1
    assert not any("\u0600" <= c <= "\u06ff" for c in out)
    assert out.split(" ")[:3] == ["minᵒ", "buwlusa,", "wahuwa"]


def test_pretokenization_matches_word_for_word():
    from tokenizers import Regex, pre_tokenizers

    split = pre_tokenizers.Split(Regex(PRETOKENIZE_PATTERN), behavior="isolated")
    pa = [p for p, _ in split.pre_tokenize_str(GAL_1_1)]
    pb = [p for p, _ in split.pre_tokenize_str(romanize(GAL_1_1))]
    assert len(pa) == len(pb) > 20
    assert [romanize(x) for x in pa] == pb


@pytest.mark.parametrize("bad", ["مِنْ a", "مِنْ, ", "١ 1", "ڤ", "پ"])
def test_refuses_ambiguous_or_unmapped_input(bad):
    with pytest.raises(ValueError):
        romanize(bad)


def test_check_dirs(tmp_path):
    a, r = tmp_path / "arb", tmp_path / "arb-latn"
    a.mkdir(), r.mkdir()
    for split, text in (("train", GAL_1_1), ("test", "قَالَ.")):
        (a / f"{split}.txt").write_text(text + "\n", encoding="utf-8")
        (r / f"{split}.txt").write_text(romanize(text) + "\n", encoding="utf-8")
        for d in (a, r):
            (d / f"{split}_ids.txt").write_text("GAL 1:1\n")
    stats = check_dirs(a, r)
    assert set(stats) == {"train", "test"} and stats["train"]["whitespace_tokens"] == len(GAL_1_1.split())
    (r / "test.txt").write_text("qaāl.\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        check_dirs(a, r)
