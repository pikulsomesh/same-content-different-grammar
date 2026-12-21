import csv
import math

from scdg.corpus_stats import byte_premium, language_row, mattr, words, write_csv


def test_byte_premium_ratio_and_skips_empty():
    ref = ["abcd", "ab", ""]
    lang = ["абвг", "a", "x"]  # Cyrillic is 2 bytes per letter
    r = byte_premium(lang, ref)
    assert r["n_aligned"] == 2
    assert math.isclose(r["byte_premium"], (8 + 1) / (4 + 2))
    assert math.isclose(r["char_premium"], 5 / 6)


def test_words_letters_marks_and_apostrophes():
    assert words("Are wa' ri b'i', Hello-World 42") == ["are", "wa'", "ri", "b'i'", "hello", "world"]
    assert words("नमस्ते दुनिया") == ["नमस्ते", "दुनिया"]  # combining vowel signs stay in the word


def test_mattr_window():
    toks = list("abab")
    assert mattr(toks, 10) == 0.5
    assert mattr(toks, 2) == 1.0
    assert math.isnan(mattr([], 5))


def test_language_row_end_to_end(tmp_path):
    root = tmp_path / "bible"
    (root / "aligned").mkdir(parents=True)
    (root / "xx").mkdir()
    eng = ["In the beginning was the word.", "And the word was with God."]
    xx = ["Am Anfang war das Wort.", "Und das Wort war bei Gott\u200b."]
    (root / "aligned" / "eng.txt").write_text("\n".join(eng) + "\n", encoding="utf-8")
    (root / "aligned" / "xx.txt").write_text("\n".join(xx) + "\n", encoding="utf-8")
    (root / "xx" / "train.txt").write_text("\n".join(xx * 20) + "\n", encoding="utf-8")
    row = language_row(root, "xx", eng, {"style": "formal", "status": "primary"}, vocab_size=300, window=5)
    assert row["n_train_verses"] == 40
    assert row["space_segmented"] == 1
    assert row["word_types"] == 8
    assert row["format_byte_share"] > 0
    assert row["bpe_tokens_per_verse"] > 0 and row["bpe_bytes_per_token"] >= 1
    assert row["translation_style"] == "formal"
    out = tmp_path / "cov.csv"
    write_csv([row], out)
    got = list(csv.DictReader(open(out, encoding="utf-8")))
    assert got[0]["lang"] == "xx"
