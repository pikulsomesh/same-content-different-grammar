"""Turkish fusionalize transform (prereg H2b)."""

from pathlib import Path

import pytest

from scdg.counterfactual import TRANSFORMS, VARIANTS, apply, read_conllu, render
from scdg.counterfactual import fusion as F

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "counterfactual"


@pytest.fixture(scope="module")
def tur():
    return list(read_conllu(FIXTURES / "tur.conllu"))


def run(sents, *names):
    return [render(apply(s, names)) for s in sents]


def test_identity_reproduces_text(tur):
    assert run(tur, "identity") == [s.meta["text"] for s in tur]


def test_fusionalize_fixture(tur):
    assert run(tur, "fusionalize") == [
        "Evvih kitapjıt okduf.",
        "İsa'caf öğrencipiy köbüf gitşez.",
        "Adam evbiç gelcip.",
        "Ben ona söyleçih ki o gelmekif.",
    ]


def test_fusionalize_is_registered():
    assert TRANSFORMS["fusionalize"] is F.fusionalize
    assert VARIANTS["tur-cf-fusionalize"].tree == ("fusionalize",)
    assert VARIANTS["tur-cf-identity"].tree == ()


def test_inputs_not_mutated(tur):
    before = [render(s) for s in tur]
    run(tur, "fusionalize")
    assert [render(s) for s in tur] == before


def test_clitic_copula_is_merged(tur):
    out = apply(tur[2], ["fusionalize"])
    assert [w.form for w in out.words] == ["Adam", "evbiç", "gelcip", "."]
    assert out.words[-1].head == 3


# ----- morphophonology ------------------------------------------------------------------------------
@pytest.mark.parametrize("stem,cells,chain", [
    ("ev", ("Plur", "1sg", "Loc"), "lerimde"),
    ("kitab", ("Sing", "none", "Acc"), "ı"),
    ("ev", ("Sing", "3sg", "Dat"), "ine"),
    ("araba", ("Sing", "none", "Dat"), "ya"),
    ("araba", ("Sing", "3sg", "Abl"), "sından"),
    ("kitap", ("Sing", "none", "Loc"), "ta"),
    ("göz", ("Plur", "3pl", "Nom"), "leri"),
    ("su", ("Sing", "none", "Gen"), "nun"),
    ("okul", ("Sing", "none", "Ins"), "la"),
])
def test_noun_chain(stem, cells, chain):
    assert F.noun_chain(stem, *cells) == chain


@pytest.mark.parametrize("stem,cells,chain", [
    ("gel", ("PROG", "PST", "1sg"), "iyordum"),
    ("yap", ("PAST", "none", "3pl"), "tılar"),
    ("gel", ("FUT", "none", "1sg"), "eceğim"),
    ("oku", ("FUT", "none", "3sg"), "yacak"),
    ("gel", ("FUT", "PST", "3sg"), "ecekti"),
    ("gel", ("EVID", "GEN", "3sg"), "miştir"),
    ("gel", ("NEGAOR", "none", "1pl"), "meyiz"),
    ("gel", ("NEGAOR", "PST", "3sg"), "mezdi"),
    ("gel", ("OPT", "none", "1pl"), "elim"),
    ("gel", ("PROG", "none", "3pl_pre"), None),
    ("gel", ("PROG", "PST", "3pl_pre"), "iyorlardı"),
    ("gör", ("COND", "none", "1pl"), "sek"),
    ("d", ("PROG", "none", "1sg"), "iyorum"),
])
def test_verb_chain(stem, cells, chain):
    assert F.verb_chain(stem, *cells) == chain


@pytest.mark.parametrize("form,lemma,cells", [
    ("verdi", "ver", ("PAST", "none", "3sg")),          # not ve-r-di (aorist + copula)
    ("diyorum", "de", ("PROG", "none", "1sg")),         # d-iyor: the vowel-less stem of de-
    ("başlıyorlar", "başla", ("PROG", "none", "3pl")),  # -Iyor eats the stem vowel
    ("yapamazsınız", "yap", ("NEGAOR", "none", "2pl")),  # inability negative
    ("gelir", "gel", ("AOR_I", "none", "3sg")),
    ("yapar", "yap", ("AOR_A", "none", "3sg")),
    ("gelmektedir", "gel", ("PROG2", "GEN", "3sg")),
])
def test_analyze_verb(form, lemma, cells):
    res = F.analyze_verb(form, {}, lemma)
    assert res is not None and res[1].cells == cells


def test_analyze_verb_respects_person():
    assert F.analyze_verb("geldim", {"Person": "3", "Number": "Sing"}, "gel") is None
    assert F.analyze_verb("geldim", {"Person": "1", "Number": "Sing"}, "gel")[1].cells == ("PAST", "none", "1sg")


def test_verbal_nouns_out_of_scope():
    assert F.analyze_verb("gelmesi", {"VerbForm": "Vnoun"}, "gel") is None


def test_noun_needs_matching_features():
    feats = {"Case": "Loc", "Number": "Plur"}
    assert F.analyze_noun("evlerde", feats, "ev")[1].cells == ("Plur", "none", "Loc")
    assert F.analyze_noun("evde", feats, "ev") is None  # parse says plural, surface is not
    assert F.analyze_noun("ev", {"Case": "Nom"}, "ev") is None  # zero-marked cell: nothing to fuse


def test_apostrophe_and_uppercase():
    stem, b = F.analyze_noun("Tanrı'ya", {"Case": "Dat"}, "Tanrı")
    assert stem == "Tanrı'"
    assert F.defuse(F.fuse_word(stem, b)) == "Tanrı'ya"
    stem, b = F.analyze_noun("EVLERDE", {"Case": "Loc", "Number": "Plur"}, "ev")
    fused = F.fuse_word(stem, b, upper=True)
    assert fused.isupper() and F.defuse(fused) == "EVLERDE"


# ----- the table ------------------------------------------------------------------------------------
def test_table_is_bijective_and_suffix_free():
    endings = list(F.ENDINGS.values())
    assert len(set(endings)) == len(endings) == len(F.NOUN_BUNDLES) + len(F.VERB_BUNDLES)
    realized = [r for e in endings for r in F._realizations(e)]
    assert len(set(realized)) == len(realized)
    assert all(len(r) == 3 for r in realized)  # equal length: no ending is a suffix of another


def test_endings_are_not_turkish_suffixes():
    real = {"lar", "ler", "dan", "den", "tan", "ten", "nın", "nin", "dır", "dir", "yor", "mış", "miş",
            "sın", "sin", "ırız", "dım", "dim", "cak", "cek"}
    assert not real & set(F.REALIZED)


def test_every_cell_roundtrips():
    for stem in ("gel", "yap", "oku", "gör", "kitap", "araba", "ev", "söz"):
        for b in F.NOUN_BUNDLES:
            chain = F.noun_chain(stem, *b.cells)
            fused = F.fuse_word(stem, b)
            assert F.defuse(fused) == stem + chain, (stem, b)
        for b in F.VERB_BUNDLES:
            chain = F.verb_chain(stem, *b.cells)
            if chain is None:
                continue
            assert F.defuse(F.fuse_word(stem, b)) == stem + chain, (stem, b)


def test_corpus_report(tur):
    r = F.corpus_report(tur)
    assert r["roundtrip_errors"] == 0
    assert r["nouns_fused"] == 6 and r["nouns_in_scope"] == 6
    assert r["verbs_fused"] == 5 and r["verbs_in_scope"] == 5
    assert r["output_types_with_several_sources"] == 0
    assert r["fused_types_also_unchanged"] == 0


def test_flexive_classes_round_trip_from_the_surface(tur):
    from scdg.counterfactual import fusion as F

    assert len(F.CLASS_ENDINGS) == F.FLEXIVE_CLASSES == 3
    for t in F.CLASS_ENDINGS:  # each class table is a bijection on all bundles
        assert len(set(t.values())) == len(t) == len(F.ENDINGS)
    assert F.CLASS_ENDINGS[0] == F.ENDINGS and F.CLASS_ENDINGS[1] != F.ENDINGS
    st = F.FusionStats()
    outs = [F.flexivize(s, st) for s in tur]
    assert st.roundtrip_errors == 0 and st.nouns_fused + st.verbs_fused > 0
    changed = 0
    for s, o in zip(tur, outs):
        for w in o.words:
            src = s.word(w.orig_id)
            if w.form != src.form:
                changed += 1
                assert F.defuse_flexive(w.form).startswith(src.form)  # class read off the stem; clitic aux merged
    assert changed


def test_flexive_is_registered():
    from scdg.counterfactual import VARIANTS

    assert VARIANTS["tur-cf-flexive"].tree == ("flexivize",)


def test_flexive_classes_use_only_rare_endings():
    # class k >= 1 used to draw from all 560 endings, including the common word-final ones the ranking
    # left out: class 1 gel + PROG2.COND.3pl gave "geller", a real Turkish form
    n = len(F.NOUN_BUNDLES) + len(F.VERB_BUNDLES)
    common = {r for e in F.ENDING_ORDER[n:] for r in F._realizations(e)}
    for t in F.CLASS_ENDINGS:
        assert set(t.values()) == set(F.ENDING_ORDER[:n])
        assert not common & {r for e in t.values() for r in F._realizations(e)}
    for b in F.VERB_BUNDLES:
        for cls in range(F.FLEXIVE_CLASSES):
            assert F.fuse_word("gel", b, cls=cls) != "geller"


def test_flexive_report_is_clean_and_checks_surface_classes(tur, monkeypatch):
    r = F.corpus_report(tur, flexive=True)
    for k in ("roundtrip_errors", "output_types_with_several_sources", "fused_types_also_unchanged",
              "stems_with_several_classes"):
        assert r[k] == 0, k
    assert r["surface_stems"] > 0
    calls = iter(range(10_000))  # a class that is not a function of the stem: alternate on every call
    monkeypatch.setattr(F, "inflection_class", lambda lemma: next(calls) % F.FLEXIVE_CLASSES)
    r = F.corpus_report(list(tur) * 2, flexive=True)
    assert r["roundtrip_errors"] == 0 and r["stems_with_several_classes"] > 0
def test_flexive_class_is_a_function_of_the_surface_stem():
    assert F.inflection_class("Ev") == F.inflection_class("ev") == F.inflection_class("ev'")
    seen = {}
    for stem in ("ev", "gel", "kitap", "yaz", "İsa'"):
        seen[stem] = F.inflection_class(stem)
    word = F.fuse_word("kitap", F.NOUN_BUNDLES[3], cls=seen["kitap"])
    assert F.defuse_flexive(word) == F.defuse(word, seen["kitap"])
