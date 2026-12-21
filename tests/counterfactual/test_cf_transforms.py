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


# "She saw him and blessed them." with an object pronoun and a subjectless second conjunct
SAW_HIM = """# text = She saw him and blessed them.
1\tShe\tshe\tPRON\t_\tCase=Nom|Gender=Fem|Number=Sing|Person=3|PronType=Prs\t2\tnsubj\t_\t_
2\tsaw\tsee\tVERB\t_\tMood=Ind|Tense=Past|VerbForm=Fin\t0\troot\t_\t_
3\thim\the\tPRON\t_\tCase=Acc|Gender=Masc|Number=Sing|Person=3|PronType=Prs\t2\tobj\t_\t_
4\tand\tand\tCCONJ\t_\t_\t5\tcc\t_\t_
5\tblessed\tbless\tVERB\t_\tMood=Ind|Tense=Past|VerbForm=Fin\t2\tconj\t_\t_
6\tthem\tthey\tPRON\t_\tCase=Acc|Number=Plur|Person=3|PronType=Prs\t5\tobj\t_\tSpaceAfter=No
7\t.\t.\tPUNCT\t_\t_\t2\tpunct\t_\t_
"""


def test_case_leaves_pronouns_with_english_case():
    from scdg.counterfactual import parse_conllu_string

    s = parse_conllu_string(SAW_HIM)[0]
    assert render(apply(s, ["case"])) == "She saw him and blessed them."


def test_case_pron_is_one_system_on_np_heads_including_pronouns(eng):
    # linguist Q27 ablation: case on every core-argument NP head, pronouns included, suppletive
    # object pronouns reset to the nominative stem
    from scdg.counterfactual import parse_conllu_string

    assert run(eng, "case_pron")[1] == "Sheka did not see the womanri whoka came."
    s = parse_conllu_string(SAW_HIM)[0]
    assert render(apply(s, ["case_pron"])) == "Sheka saw heri and blessed theyri."
    out = apply(s, ["case_pron"])
    for w in out:
        if w.base_rel in ("nsubj", "obj", "iobj") and w.upos in ("NOUN", "PROPN", "PRON"):
            assert w.form.endswith(("ka", "ri", "mu")), w.form
        if w.upos == "DET":
            assert w.form == s.word(w.id).form  # one marker per NP: determiners never take case


def test_gender_agrees_on_every_aux_copula_verb_and_predicative_adjective(eng):
    # registered validity condition (prereg H4, linguist Q28)
    from scdg.counterfactual import parse_conllu_string

    out = run(eng, "gender_add")
    assert out[1] == "She dida not seea the woman who camea."  # aux + verb; relative clause -> woman
    assert out[2] == "He waso goodo."  # copula + predicative adjective
    s = parse_conllu_string(SAW_HIM)[0]
    assert render(apply(s, ["gender_add"])) == "She sawa him and blesseda them."  # shared subject
    for sent in eng:
        g = apply(sent, ["gender_add"])
        for w, orig in zip(g, sent):
            if orig.upos in ("AUX", "VERB") and orig.feats.get("VerbForm") not in ("Inf", "Ger") \
                    or orig.base_rel in ("aux", "cop"):
                assert w.form != orig.form, f"{orig.form} did not agree"


def test_gender_add_english(eng):
    assert run(eng, "gender_add") == [
        "The king gaveo the oldo man a house in the city.",
        "She dida not seea the woman who camea.",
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

    remover = GenderRemover().fit([sent("पापी", "Masc"), sent("पापी", "Masc"), sent("पापी", "Fem")])
    assert render(remover(sent("पापी", "Fem"))) == "पापी आदमी"  # invariant adjective untouched
    assert render(remover(sent("अच्छी", "Fem", lemma="अच्छा"))) == "अच्छा आदमी"


def test_single_masculine_tag_is_not_enough_for_invariance():
    from scdg.counterfactual import Sentence

    def sent(gender):
        return Sentence.from_rows([
            {"id": 1, "form": "देती", "lemma": "दे", "upos": "VERB",
             "feats": {"Gender": gender, "Number": "Sing", "Aspect": "Imp"}, "head": 0, "deprel": "root"},
        ])

    remover = GenderRemover().fit([sent("Masc"), sent("Fem")])  # one tagging error
    assert render(remover(sent("Fem"))) == "देता"


def test_gender_remove_audit(hin):
    from scdg.counterfactual.morph import audit_gender_remove

    a = audit_gender_remove(hin, GenderRemover().fit(hin))
    assert a["agreement_targets"] == 6  # अच्छी, गई, की, की, रही, थीं
    assert a["residual_feminine"] == 0
    assert a["ke_from_singular_direct"] == 0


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
    assert run(eng, "sov", "case")[1] == "She the womanri who came did not see."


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


# ----- positive control (H1b) -------------------------------------------------------------------
def test_localshuffle_is_fixed_and_invertible(eng):
    from scdg.counterfactual.impossible import unshuffle, window_permutations

    assert window_permutations(7) == window_permutations(7)  # same seed for every sentence
    order = window_permutations(7)
    assert sorted(order[:3]) == [0, 1, 2] and sorted(order[3:6]) == [3, 4, 5] and order[6] == 6
    for s in eng:
        out = apply(s, ["localshuffle"])
        assert sorted(w.form for w in out) == sorted(w.form for w in s)
        assert unshuffle([w.form for w in out]) == [w.form for w in s]
    assert run(eng, "localshuffle") != [s.meta["text"] for s in eng]


def test_consistent_head_final_is_one_stack_everywhere(eng):
    from scdg.counterfactual import VARIANTS
    from scdg.counterfactual.slices import H1B_VARIANTS
    from scdg.rq4.compose import FIXED_VARIANTS

    stack = ("case_pron", "head_final", "sov")
    assert VARIANTS["eng-cf-consistent_head_final"].tree == stack
    assert H1B_VARIANTS["consistent_head_final"] == stack
    assert tuple(FIXED_VARIANTS["consistent_head_final"]) == stack
    s = next(s for s in eng if render(s).startswith("She did not see"))
    assert render(apply(s, list(stack))) == "Sheka whoka came the womanri did not see."


def test_reorder_keeps_unchanged_subtrees_in_source_order():
    # Non-projective tree: "on the issue" depends on "hearing" across "is scheduled". sov changes only the
    # first clause; the second keeps its S-V order, so none of its words (including the crossing arc) move.
    from conftest import FIXTURES

    from scdg.counterfactual import read_conllu

    (s,) = read_conllu(FIXTURES / "eng_nonproj.conllu")
    assert render(apply(s, ["identity"])) == s.meta["text"]
    assert render(apply(s, ["sov"])) == "He bread ate ; a hearing is scheduled on the issue today ."
    # a block the rule moves travels whole (here the subject "a hearing on the issue")
    assert render(apply(s, ["vso"])) == "Ate he bread ; is scheduled a hearing on the issue today ."
    # "the issue on" is rearranged inside the slots its words held; "is scheduled" stays between them
    assert render(apply(s, ["postpositions"])) == "He ate bread ; a hearing is scheduled the issue on today ."
    assert apply(s, ["relcl_pre"]) is s  # a rule that does not fire leaves the sentence untouched


def test_verb_final_moves_everything_after_the_verb(eng):
    got = {render(s): render(apply(s, ["verb_final"])) for s in eng}
    assert got["The king gave the old man a house in the city."] == "The king the old man a house in the city gave."
    assert got["She did not see the woman who came."] == "She the woman who came did not see."
    assert got["He was good."] == "He good was."
    # conjuncts stay after the clause-final verb; each conjunct is verb-final itself
    assert got["Then Moses and Aaron built an altar, and they prayed."] == (
        "Then Moses and Aaron an altar built, and they prayed.")


def test_verb_final_differs_from_sov_on_obliques(eng):
    s = next(s for s in eng if render(s).startswith("The king gave"))
    assert render(apply(s, ["sov"])) == "The king the old man a house in the city gave."  # oblique inside O here
    from scdg.counterfactual import parse_conllu_string

    t = parse_conllu_string(
        "1\tHe\the\tPRON\t_\t_\t2\tnsubj\t_\t_\n"
        "2\tbuilt\tbuild\tVERB\t_\t_\t0\troot\t_\t_\n"
        "3\thouses\thouse\tNOUN\t_\t_\t2\tobj\t_\t_\n"
        "4\tin\tin\tADP\t_\t_\t5\tcase\t_\t_\n"
        "5\tJudah\tJudah\tPROPN\t_\t_\t2\tobl\t_\tSpaceAfter=No\n"
        "6\t.\t.\tPUNCT\t_\t_\t2\tpunct\t_\t_\n\n")[0]
    assert render(apply(t, ["sov"])) == "He houses built in Judah."      # S-O-V-X (secondary)
    assert render(apply(t, ["verb_final"])) == "He in Judah houses built."  # X-O-V (H1b primary)


def test_localshuffle_doses_are_nested_and_deterministic():
    from scdg.counterfactual import parse_conllu_string
    from scdg.counterfactual.impossible import hash_unit, sentence_key

    rows = "".join(f"{i}\tw{i}\tw\tNOUN\t_\t_\t0\troot\t_\t_\n" if i == 1 else
                   f"{i}\tw{i}\tw\tNOUN\t_\t_\t1\tdep\t_\t_\n" for i in range(1, 7))
    base = parse_conllu_string(rows + "\n")[0]
    sents = []
    for k in range(400):
        s = base.copy()
        s.words[0].form = f"x{k}"
        sents.append(s)
    hit = {p: {sentence_key(s) for s in sents if render(apply(s, [p])) != render(s)}
           for p in ("localshuffle_p10", "localshuffle_p25", "localshuffle")}
    assert hit["localshuffle_p10"] <= hit["localshuffle_p25"] <= hit["localshuffle"]  # same hash, growing p
    assert 0.05 < len(hit["localshuffle_p10"]) / 400 < 0.15
    assert 0.18 < len(hit["localshuffle_p25"]) / 400 < 0.32
    assert hash_unit("a", "s") == hash_unit("a", "s")


def test_parsenoise_swaps_two_constituents_in_a_share_of_sentences(eng):
    from scdg.counterfactual.impossible import parse_noise

    always = parse_noise(rate=1.0)
    for s in eng:
        out = always(s)
        assert sorted(w.form for w in out.words) == sorted(w.form for w in s.words)  # a permutation
        assert render(always(s)) == render(out)  # deterministic
    assert any(render(always(s)) != render(s) for s in eng)
    never = parse_noise(rate=0.0)
    assert all(never(s) is s for s in eng)
