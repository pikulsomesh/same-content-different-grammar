"""Exploratory per-verse difficulty (scdg.analysis.verses): metadata helpers and recovery of the fake truth."""

import numpy as np
import pandas as pd
import pytest

from scdg.analysis import fake, verses
from scdg.analysis.load import load_languages, load_results


def test_parse_ref_formats():
    assert verses.parse_ref("GAL 1:1") == ("GAL", 1, 1)
    assert verses.parse_ref("1TH 5:26-28") == ("1TH", 5, 26)
    assert verses.parse_ref("COL 1:31-2:1") == ("COL", 1, 31)
    assert verses.parse_ref("ROM.3.4") == ("ROM", 3, 4)
    assert verses.parse_ref("v1") is None


def test_sections_cover_every_test_book_and_override_in_order():
    sec = verses.load_sections()
    books = [b.strip() for b in open("data/bible/test_books.txt") if b.strip() and not b.startswith("#")]
    assert set(sec["book"]) == set(books)
    got = verses.content_type(["GAL 1:1", "GAL 1:15", "GAL 3:1", "GAL 5:20", "GAL 5:25", "COL 4:10", "JAS 2:20",
                               "ROM 1:1"], sec)
    assert got == ["names_lists", "narrative", "argument", "names_lists", "exhortation", "names_lists", "argument",
                   None]


def test_proper_noun_density_skips_sentence_initial_and_divine_names():
    p, d, n = verses.proper_noun_density("Paul, an apostle, to the churches of Galatia: Grace to you from God.")
    assert n == 13 and d == pytest.approx(1 / 13)
    assert p == pytest.approx(1 / 13)  # Galatia; Paul and Grace are sentence-initial
    assert verses.proper_noun_density("") == (0.0, 0.0, 0)


def test_build_verse_meta(tmp_path):
    (tmp_path / "dev.txt").write_text("Tychicus will tell you.\nand Mark greets you\n")
    (tmp_path / "dev_ids.txt").write_text("COL 4:7\nCOL 4:10\n")
    df = verses.build_verse_meta(tmp_path, tmp_path / "m.csv", split="dev")
    assert list(df["verse_id"]) == ["COL 4:7", "COL 4:10"]
    assert df["proper_noun_density"].tolist() == [0.0, 0.25]


def test_fake_verse_ids_are_test_books():
    ids = fake.test_verse_ids(60)
    assert len(ids) == len(set(ids)) == 60
    assert {verses.parse_ref(i)[0] for i in ids} == {"GAL", "EPH", "PHP", "COL", "1TH", "2TH", "JAS", "1PE"}


@pytest.fixture(scope="module")
def verse_fit(tmp_path_factory):
    base = tmp_path_factory.mktemp("vfake")
    fake.generate(base / "results", n_items=240, seeds=2, cf_seeds=1, n_checkpoints=3, scale=False,
                  counterfactual=False, extra_translations=False, seed=3,
                  langs=["eng", "deu", "spa", "rus", "hin", "tam", "tur", "jpn", "cmn", "arb", "swh", "yor", "fin",
                         "kor", "tha", "ind"])
    res = load_results(base / "results").registered()
    langs = load_languages(base / "languages.csv")
    vd = verses.analyze(res, langs, base / "results", base / "tables", verse_meta=base / "verse_meta.csv")
    return vd, base / "tables"


def test_recovers_planted_verse_effects(verse_fit):
    vd, tables = verse_fit
    assert vd["status"] == "ok"
    reg = pd.DataFrame(vd["regression"]).set_index(["outcome", "term"])
    ln2 = np.log2(np.e)
    names = reg.loc[("mean_S", "content_type=names_lists")]
    assert names["ci_lo"] < fake.VERSE_EFFECTS["names_lists"] * ln2 < names["ci_hi"]
    assert reg.loc[("mean_S", "proper_noun_density"), "ci_lo"] > 0
    # translation freedom drives language-specificity, not shared difficulty
    assert reg.loc[("sd_S_across_langs", "translation_freedom"), "ci_lo"] > 0
    assert abs(reg.loc[("mean_S", "log2_length"), "coef"]) < 0.02  # length is partialled out of S
    c = vd["correlation"]
    assert 0.1 < c["mean_pairwise_rho_S"] < 0.8 and c["split_half_reliability_S"] > 0.8
    assert c["mean_pairwise_rho_D"] > c["mean_pairwise_rho_S"]
    v = pd.read_csv(tables / "verse_difficulty.csv")
    he = v[v["class"] == "hard_everywhere"]
    assert len(he) > 0 and (he["content_type"] == "names_lists").mean() > 0.5
    assert (tables / "verse_difficulty_lang_corr.csv").exists()


def test_skips_without_enough_verses(loaded, tmp_path):
    res, langs = loaded
    small = langs[langs["lang"].isin(["eng", "deu"])]
    assert verses.analyze(res, small, "nowhere", tmp_path)["status"] == "skipped"
