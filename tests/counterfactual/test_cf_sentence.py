import pytest

from scdg.counterfactual import Sentence, Word, format_conllu, parse_conllu_string, render


def test_identity_render_matches_source_text(eng, hin):
    for s in eng + hin:
        assert render(s) == s.meta["text"]


def test_conllu_roundtrip(eng, hin):
    for s in eng + hin:
        again = parse_conllu_string(format_conllu(s))[0]
        assert [w.form for w in again] == [w.form for w in s]
        assert [w.head for w in again] == [w.head for w in s]
        assert render(again) == render(s)


def test_rows_roundtrip(eng):
    s = eng[0]
    again = Sentence.from_rows(s.to_rows(), s.meta)
    assert render(again) == render(s)
    assert again.init_cap


def test_reordered_remaps_heads(eng):
    s = eng[2]  # He was good .
    r = s.reordered([3, 2, 1, 4])
    assert [w.form for w in r] == ["good", "was", "He", "."]
    assert r.word(1).head == 0 and r.word(2).head == 1 and r.word(3).head == 1
    assert render(r) == "Good was he."


def test_without_refuses_to_orphan(eng):
    s = eng[2]
    with pytest.raises(ValueError):
        s.without({3})  # 'good' heads the other words


def test_inserted_shifts_ids(eng):
    s = eng[2]
    r = s.inserted(3, Word(id=0, form="very", upos="ADV", head=3, deprel="advmod"))
    assert [w.form for w in r] == ["He", "was", "very", "good", "."]
    assert r.word(3).head == 4 and r.word(1).head == 4
    assert render(r) == "He was very good."


def test_transforms_do_not_mutate_input(eng):
    from scdg.counterfactual import TRANSFORMS

    before = [format_conllu(s) for s in eng]
    for fn in TRANSFORMS.values():
        for s in eng:
            fn(s)
    assert [format_conllu(s) for s in eng] == before
