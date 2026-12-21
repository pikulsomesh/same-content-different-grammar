"""Tests for RQ4: engineered variants, French creolization ladder, content-spec serialization."""
import json

import pytest

from scdg.rq4 import compose, morph, spec_language
from scdg.rq4.types import Sentence, render


def conllu(text: str) -> Sentence:
    rows = []
    for line in text.strip().splitlines():
        c = line.split("\t") if "\t" in line else line.split()
        if "-" in c[0] or "." in c[0]:
            continue
        rows.append(dict(id=c[0], form=c[1], lemma=c[2], upos=c[3], xpos=c[4], feats=c[5], head=c[6],
                         deprel=c[7], misc=c[9] if len(c) > 9 else "_"))
    return Sentence.from_rows(rows)


def heads_ok(s: Sentence) -> bool:
    ids = {w.id for w in s.words}
    return [w.id for w in s.words] == list(range(1, len(s.words) + 1)) and all(
        w.head == 0 or w.head in ids for w in s.words)


EN = conllu("""
1 The the DET DT Definite=Def|PronType=Art 2 det _ _ _
2 children child NOUN NNS Number=Plur 3 nsubj _ _ _
3 went go VERB VBD Mood=Ind|Tense=Past|VerbForm=Fin 0 root _ _ _
4 to to ADP IN _ 6 case _ _ _
5 a a DET DT Definite=Ind|PronType=Art 6 det _ _ _
6 better good ADJ JJR Degree=Cmp 3 obl _ SpaceAfter=No _
7 . . PUNCT . _ 3 punct _ _ _
""")


def test_regularize_en():
    out = morph.regularize_en(EN)
    assert render(out) == "The childs goed to a gooder."
    assert [w.lemma for w in out.words] == [w.lemma for w in EN.words]


# "Il ne l'a pas mangé." / "Les petites filles chantaient." / "Elle est grande."
FR_NEG = conllu("""
1 Il il PRON _ Gender=Masc|Number=Sing|Person=3|PronType=Prs 5 nsubj _ _
2 ne ne ADV _ Polarity=Neg 5 advmod _ _
3 l' le PRON _ Number=Sing|Person=3|PronType=Prs 5 obj _ SpaceAfter=No
4 a avoir AUX _ Mood=Ind|Number=Sing|Person=3|Tense=Pres|VerbForm=Fin 5 aux _ _
5 mangé manger VERB _ Gender=Masc|Number=Sing|Tense=Past|VerbForm=Part 0 root _ _
6 pas pas ADV _ Polarity=Neg 5 advmod _ SpaceAfter=No
7 . . PUNCT _ _ 5 punct _ _
""")
FR_NP = conllu("""
1 Les le DET _ Definite=Def|Number=Plur|PronType=Art 3 det _ _
2 petites petit ADJ _ Gender=Fem|Number=Plur 3 amod _ _
3 filles fille NOUN _ Gender=Fem|Number=Plur 4 nsubj _ _
4 chantaient chanter VERB _ Mood=Ind|Number=Plur|Person=3|Tense=Imp|VerbForm=Fin 0 root _ SpaceAfter=No
5 . . PUNCT _ _ 4 punct _ _
""")
FR_COP = conllu("""
1 Elle il PRON _ Gender=Fem|Number=Sing|Person=3|PronType=Prs 3 nsubj _ _
2 est être AUX _ Mood=Ind|Number=Sing|Person=3|Tense=Pres|VerbForm=Fin 3 cop _ _
3 grande grand ADJ _ Gender=Fem|Number=Sing 0 root _ SpaceAfter=No
4 . . PUNCT _ _ 3 punct _ _
""")
FR_POSS = conllu("""
1 Je je PRON _ Number=Sing|Person=1|PronType=Prs 2 nsubj _ _
2 vois voir VERB _ Mood=Ind|Number=Sing|Person=1|Tense=Pres|VerbForm=Fin 0 root _ _
3 mon son DET _ Gender=Masc|Number=Sing|Number[psor]=Sing|Person=1|Poss=Yes|PronType=Prs 4 det _ _
4 livre livre NOUN _ Gender=Masc|Number=Sing 2 obj _ SpaceAfter=No
5 . . PUNCT _ _ 2 punct _ _
""")


def ladder(s):
    for name in morph.CREOLE_LADDER:
        s = morph.RQ4_TRANSFORMS[name](s)
        assert heads_ok(s), name
    return s


def test_creole_ladder_negation_compound_past():
    out = ladder(FR_NEG)
    # Haitian: "Li pa t manje l."
    assert render(out) == "Lui pas té manger lui."


def test_creole_ladder_np_imperfect():
    # Haitian: "Ti fi yo t ap chante."
    assert render(ladder(FR_NP)) == "Petit fille eux té après chanter."


def test_creole_ladder_zero_copula():
    # Haitian: "Li gran."
    assert render(ladder(FR_COP)) == "Lui grand."


def test_creole_possessive_postposed():
    # Haitian: "Mwen wè liv mwen."
    assert render(ladder(FR_POSS)) == "Moi voir livre moi."


def test_each_step_is_single_feature():
    # each step changes only its own feature: invariant_np leaves verbs and pronouns alone
    out = morph.fr_invariant_np(FR_NEG)
    assert render(out) == render(FR_NEG)
    out = morph.fr_negation(FR_COP)
    assert render(out) == render(FR_COP)


def test_build_pipeline_orders_and_rejects_conflicts():
    assert compose.build_pipeline(["sov", "case", "regularize_en", "postpositions"]) == [
        "regularize_en", "case", "postpositions", "sov"]
    with pytest.raises(ValueError):
        compose.build_pipeline(["sov", "vso"])
    with pytest.raises(ValueError):
        compose.build_pipeline(["head_final", "postpositions"])
    with pytest.raises(KeyError):
        compose.build_pipeline(["not_a_transform"])


def test_apply_pipeline_with_stub_registry():
    calls = []

    def tag(name):
        def f(s):
            calls.append(name)
            return s
        return f

    reg = {n: tag(n) for n in ("case", "sov", "regularize_en")}
    compose.apply_pipeline(EN, ["sov", "case", "regularize_en"], reg)
    assert calls == ["regularize_en", "case", "sov"]
    with pytest.raises(KeyError):
        compose.apply_pipeline(EN, ["vso"], reg)


def test_select_features_rule():
    n = 200
    effects = [
        compose.FeatureEffect("sov", [-0.5 + 0.01 * (i % 5) for i in range(n)]),   # helpful
        compose.FeatureEffect("vso", [-0.2 + 0.01 * (i % 5) for i in range(n)]),   # helpful, weaker: same group
        compose.FeatureEffect("case", [0.3 - 0.01 * (i % 5) for i in range(n)]),   # harmful
        compose.FeatureEffect("regularize_en", [(-1) ** i * 0.5 for i in range(n)]),  # noise, mean 0
        compose.FeatureEffect("postpositions", [-0.1] * n),
        compose.FeatureEffect("relcl_pre", [-0.1] * n),
        compose.FeatureEffect("head_final", [-0.15] * n),  # worse than its parts combined (-0.2)
    ]
    sel = compose.select_features(effects)
    assert sel.chosen == ["postpositions", "relcl_pre", "sov"]
    assert {r["name"] for r in sel.table if r["helpful"]} == {"sov", "vso", "postpositions", "relcl_pre",
                                                               "head_final"}


SPEC = {
    "id": "doc_004217",
    "genre": "narrative",
    "register": "neutral",
    "length": {"sentences": 8},
    "setting": {"place": "market", "time": "morning"},
    "entities": [
        {"id": "E1", "type": "person", "role": "seller", "sex": "female", "name": "NAME_1"},
        {"id": "E3", "type": "object", "concept": "mango", "count": 3},
    ],
    "events": [
        {"id": "V2", "predicate": "drop", "agent": "E2", "theme": "E3", "time": "past"},
        {"id": "V1", "predicate": "sell", "agent": "E1", "theme": "E3", "time": "past"},
    ],
    "relations": [{"type": "cause", "from": "V2", "to": "V1"}],
    "discourse": {"event_order": ["V1", "V2"], "point": "kindness after an accident"},
    "tasks": {"summary_sentences": 2, "questions": ["why V3"]},
}


def test_serialize_spec_formats():
    j = spec_language.serialize_spec(SPEC, "json")
    assert json.loads(j) == {k: v for k, v in SPEC.items() if k not in ("id", "tasks")}
    c = spec_language.serialize_spec(SPEC, "compact")
    assert "doc_004217" not in c and "why" not in c
    assert c.index("(ev V1 sell") < c.index("(ev V2 drop")  # discourse order
    assert '(disc point="kindness after an accident")' in c
    assert c.count("(") == c.count(")")
    assert len(c.encode()) < len(j.encode())


EN_FRAMES = conllu("""
1 Jesus Jesus PROPN NNP Number=Sing 2 nsubj _ _
2 gave give VERB VBD Mood=Ind|Tense=Past|VerbForm=Fin 0 root _ _
3 them they PRON PRP Case=Acc|Number=Plur|Person=3|PronType=Prs 2 iobj _ _
4 bread bread NOUN NN Number=Sing 2 obj _ _
5 in in ADP IN _ 6 case _ _
6 Galilee Galilee PROPN NNP Number=Sing 2 obl _ _
7 because because SCONJ IN _ 10 mark _ _
8 they they PRON PRP Case=Nom|Number=Plur|Person=3|PronType=Prs 10 nsubj _ _
9 did do AUX VBD Mood=Ind|Tense=Past|VerbForm=Fin 10 aux _ _
10 not not PART RB _ 11 advmod _ _
11 eat eat VERB VB VerbForm=Inf 2 advcl _ SpaceAfter=No
12 . . PUNCT . _ 2 punct _ _
""")


def test_frames_from_sentence():
    # fix the toy parse: 'not' attaches to eat, 'they'/'did'/'because' too
    s = Sentence.from_rows([dict(id=w.id, form=w.form, lemma=w.lemma, upos=w.upos, feats=w.feats,
                                 head=(11 if w.id in (7, 8, 9, 10) else w.head), deprel=w.deprel)
                            for w in EN_FRAMES.words])
    frames = spec_language.frames_from_sentence(s)
    assert frames[0] == {"id": "F1", "predicate": "give", "time": "past", "agent": "jesus", "recipient": "THEY",
                         "theme": "bread", "obl_in": "galilee", "links": ["advcl_because:F2"]}
    assert frames[1] == {"id": "F2", "predicate": "eat", "time": "past", "agent": "THEY", "neg": "yes"}
    line = spec_language.serialize_frames(frames)
    assert line.startswith("(F1 give agent=jesus") and "(F2 eat agent=THEY neg=yes time=past)" in line


def test_registry_names_are_all_groupable():
    # every feature transform the registry offers must belong to a feature group (identity is the control)
    for name in compose.registry():
        if name == "identity" or name.startswith("fr_"):
            continue
        compose.group_of(name)


def test_select_features_skips_positive_control():
    n = 200
    effects = [
        compose.FeatureEffect("localshuffle", [-0.9] * n),  # would win if selectable
        compose.FeatureEffect("sov", [-0.5 + 0.01 * (i % 5) for i in range(n)]),
    ]
    sel = compose.select_features(effects)
    assert sel.chosen == ["sov"]
    assert "localshuffle" not in {r["name"] for r in sel.table}
    assert "localshuffle" in compose.build_pipeline(["localshuffle", "sov"])


def test_rq4_build_variant_writes_one_line_per_verse(tmp_path):
    """Sentences of one verse share a line (as in scdg.counterfactual.build); a verse with no parse stays blank."""
    import importlib.util
    from pathlib import Path

    from scdg.counterfactual.build import render_variant
    from scdg.counterfactual.registry import TRANSFORMS, VARIANTS
    from scdg.counterfactual.sentence import read_conllu

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("rq4_build", root / "scripts" / "rq4_build.py")
    rq4_build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rq4_build)
    fixture = root / "tests" / "fixtures" / "counterfactual" / "eng.conllu"
    out = tmp_path / "sov.txt"
    assert rq4_build.main(["variant", "--conllu", str(fixture), "--pipeline", "sov", "--out", str(out)]) == 0
    sents = list(read_conllu(fixture))
    verses = [[s for s in sents if s.meta["line"] == str(i)] for i in range(3)]
    want = [render_variant(v, VARIANTS["eng-cf-sov"], TRANSFORMS) for v in verses]
    assert out.read_text(encoding="utf-8") == "\n".join(want) + "\n"
    assert want[1] == "She the woman who came did not see. He good was."

    gap = tmp_path / "gap.conllu"  # verse 1 has no parse (blank line in the base corpus)
    gap.write_text(fixture.read_text(encoding="utf-8").replace("# line = 1\n", "# line = 3\n")
                   .replace("# line = 2\n", "# line = 4\n"), encoding="utf-8")
    assert rq4_build.main(["variant", "--conllu", str(gap), "--pipeline", "sov", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").split("\n") == [want[0], "", "", want[1], want[2], ""]


def test_select_features_bootstrap_seeded_per_transform():
    """A transform's bootstrap bound must not depend on which other transforms are listed, or in what order."""
    import random

    rng = random.Random(1)
    deltas = {n: [rng.gauss(-0.01, 0.05) for _ in range(50)] for n in ("sov", "case", "postpositions")}

    def upper(names):
        sel = compose.select_features(compose.FeatureEffect(n, deltas[n]) for n in names)
        return {r["name"]: r["upper"] for r in sel.table}

    alone = upper(["case"])
    assert upper(["sov", "case"])["case"] == alone["case"]
    assert upper(["postpositions", "case", "sov"]) == upper(["sov", "postpositions", "case"])
    assert compose.transform_seed(0, "case") == compose.transform_seed(0, "case") != compose.transform_seed(0, "sov")
