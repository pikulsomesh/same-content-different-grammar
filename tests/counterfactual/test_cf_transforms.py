import pytest

from scdg.counterfactual import TRANSFORMS, VARIANTS, GenderRemover, apply, render


def run(sents, *names):
    return [render(apply(s, names)) for s in sents]


# ----- clause order ------------------------------------------------------------------------------
def test_sov_english(eng):
    assert run(eng, "sov") == [
        "The king the old man a house in the city gave.",
        "She the woman who came did not see.",
        "He good was.",
        "Then Moses and Aaron an altar built, and they prayed.",
    ]


def test_vso_english(eng):
    assert run(eng, "vso") == [
        "Gave the king the old man a house in the city.",
        "Did not see she the woman who came.",
        "Was he good.",
        "Then built Moses and Aaron an altar, and prayed they.",
    ]


def test_svo_is_identity_on_english(eng):
    assert run(eng, "svo") == [s.meta["text"] for s in eng]


def test_sov_is_identity_on_hindi(hin):
    assert run(hin, "sov") == [s.meta["text"] for s in hin]


def test_svo_hindi(hin):
    assert run(hin, "svo") == [
        "राजा ने शहर में बनाया घर।",
        "वह अच्छी लड़की घर गई।",
        "उसने देखा था राजा की बेटी को।",
        "वे नदी की ओर जा रही थीं।",
    ]


def test_vso_hindi_keeps_auxiliaries_with_verb(hin):
    assert run(hin, "vso")[3] == "जा रही थीं वे नदी की ओर।"


def test_relative_pronoun_stays_clause_initial(eng):
    # "who" is the subject of "came" but stays first in its clause
    assert "who came" in run(eng, "vso")[1]


# ----- head direction ----------------------------------------------------------------------------
def test_postpositions_english(eng):
    assert run(eng, "postpositions")[0] == "The king gave the old man a house the city in."


def test_prepositions_hindi(hin):
    assert run(hin, "prepositions") == [
        "ने राजा में शहर घर बनाया।",
        "वह अच्छी लड़की घर गई।",
        "उसने को की राजा बेटी देखा था।",
        "वे की ओर नदी जा रही थीं।",
    ]


def test_relcl_pre_english(eng):
    assert run(eng, "relcl_pre")[1] == "She did not see who came the woman."


def test_head_final_is_postpositions_plus_relcl_pre(eng):
    assert run(eng, "head_final") == run(eng, "postpositions", "relcl_pre")


def test_head_direction_does_not_move_verbs(eng):
    for s in eng:
        out = apply(s, ["head_final"])
        verbs = [w.form for w in out if w.upos in ("VERB", "AUX")]
        assert verbs == [w.form for w in s if w.upos in ("VERB", "AUX")]


# ----- morphology --------------------------------------------------------------------------------
def test_case_english(eng):
    assert run(eng, "case") == [
        "The kingka gave the old manmu a houseri in the city.",
        "She did not see the womanri who came.",
        "He was good.",
        "Then Moseska and Aaronka built an altarri, and they prayed.",
    ]


def test_gender_add_english(eng):
    assert run(eng, "gender_add") == [
        "The king gaveo the oldo man a house in the city.",
        "She dida not see the woman who cameo.",
        "He waso goodo.",
        "Then Moses and Aaron builto an altar, and they prayedo.",
    ]


def test_gender_add_is_deterministic(eng):
    from scdg.counterfactual.morph import noun_gender

    assert noun_gender("woman") == "Fem" and noun_gender("king") == "Masc"
    assert noun_gender("altar") == noun_gender("Altar")
    assert {noun_gender(w) for w in ["house", "city", "altar", "river", "bread", "stone", "tree", "sea"]} == {"Masc", "Fem"}


def test_gender_remove_hindi(hin):
    assert run(hin, "gender_remove") == [
        "राजा ने शहर में घर बनाया।",
        "वह अच्छा लड़की घर गया।",
        "उसने राजा के बेटी को देखा था।",
        "वे नदी के ओर जा रहे थे।",
    ]


@pytest.mark.parametrize("form,lemma,upos,feats,expected", [
    ("गई", "जा", "VERB", {"Aspect": "Perf", "Number": "Sing"}, "गया"),
    ("गईं", "जा", "VERB", {"Aspect": "Perf", "Number": "Plur"}, "गए"),
    ("दी", "दे", "VERB", {"Aspect": "Perf", "Number": "Sing"}, "दिया"),
    ("की", "कर", "VERB", {"Aspect": "Perf", "Number": "Sing"}, "किया"),
    ("हुई", "हो", "AUX", {"Aspect": "Perf", "Number": "Sing"}, "हुआ"),
    ("करती", "कर", "VERB", {"Aspect": "Imp", "Number": "Sing"}, "करता"),
    ("करतीं", "कर", "VERB", {"Aspect": "Imp", "Number": "Plur"}, "करते"),
    ("जाएगी", "जा", "VERB", {"Number": "Sing", "Tense": "Fut"}, "जाएगा"),
    ("थी", "था", "AUX", {"Number": "Sing"}, "था"),
    ("थीं", "था", "AUX", {"Number": "Plur"}, "थे"),
    ("आई", "आ", "VERB", {"Aspect": "Perf", "Number": "Sing"}, "आया"),
    ("बड़ी", "बड़ा", "ADJ", {"Case": "Acc", "Number": "Sing"}, "बड़े"),
])
def test_masculine_by_rule(form, lemma, upos, feats, expected):
    from scdg.counterfactual import Word
    from scdg.counterfactual.morph import masculine_by_rule

    w = Word(id=1, form=form, lemma=lemma, upos=upos, feats={**feats, "Gender": "Fem"})
    assert masculine_by_rule(w) == expected


def test_gender_remover_uses_corpus_and_keeps_invariant_forms(hin):
    from scdg.counterfactual import Sentence

    def sent(form, gender, lemma="पापी", upos="ADJ"):
        return Sentence.from_rows([
            {"id": 1, "form": form, "lemma": lemma, "upos": upos, "feats": {"Gender": gender, "Number": "Sing"},
             "head": 2, "deprel": "amod"},
            {"id": 2, "form": "आदमी", "lemma": "आदमी", "upos": "NOUN", "feats": {"Number": "Sing"},
             "head": 0, "deprel": "root"},
        ])

    remover = GenderRemover().fit([sent("पापी", "Masc"), sent("पापी", "Fem")])
    assert render(remover(sent("पापी", "Fem"))) == "पापी आदमी"  # invariant adjective untouched
    assert render(remover(sent("अच्छी", "Fem", lemma="अच्छा"))) == "अच्छा आदमी"


# ----- pro-drop ----------------------------------------------------------------------------------
def test_prodrop_english(eng):
    assert run(eng, "prodrop") == [
        "The king gave the old man a house in the city.",
        "Did not see the woman who came.",
        "Was good.",
        "Then Moses and Aaron built an altar, and prayed.",
    ]


def test_prodrop_hindi_drops_ergative_marker_too(hin):
    out = run(hin, "prodrop")
    assert out[2] == "राजा की बेटी को देखा था।"
    assert out[3] == "नदी की ओर जा रही थीं।"


def test_prodrop_keeps_relative_pronouns(eng):
    assert "who came" in run(eng, "prodrop")[1]


# ----- composition and registry ------------------------------------------------------------------
def test_composition_is_order_independent_for_case_and_order(eng):
    assert run(eng, "sov", "case") == run(eng, "case", "sov")


def test_composed_2x2(eng):
    assert run(eng, "sov", "case")[0] == "The kingka the old manmu a houseri in the city gave."


def test_every_variant_resolves(eng, hin):
    from scdg.counterfactual import TEXT_TRANSFORMS

    for v in VARIANTS.values():
        assert all(t in TRANSFORMS for t in v.tree)
        assert all(t in TEXT_TRANSFORMS for t in v.text)
        assert v.dirname.startswith(v.lang + "-cf-")


def test_word_order_only_permutes(eng, hin):
    for s in eng + hin:
        for name in ["sov", "vso", "svo", "head_final", "head_initial"]:
            out = apply(s, [name])
            assert sorted(w.form for w in out) == sorted(w.form for w in s)
