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


_PAREN = """# text = They met (twice).
1	They	they	PRON	PRP	_	2	nsubj	_	_
2	met	meet	VERB	VBD	_	0	root	_	_
3	(	(	PUNCT	-LRB-	_	4	punct	_	SpaceAfter=No
4	twice	twice	ADV	RB	_	2	advmod	_	SpaceAfter=No
5	)	)	PUNCT	-RRB-	_	4	punct	_	SpaceAfter=No
6	.	.	PUNCT	.	_	2	punct	_	SpaceAfter=No

"""


def test_moved_word_is_not_glued_to_punctuation_unspaced_only_before_punctuation():
    s = parse_conllu_string(_PAREN)[0]
    assert render(s) == "They met (twice)."
    # ")" and "." were unspaced only because punctuation or the line end followed them
    assert render(s.reordered([1, 3, 4, 5, 2, 6])) == "They (twice) met."
    assert render(s.reordered([3, 4, 5, 6, 1, 2])) == "(Twice). they met"
    # attachment to a word is kept: "(" stays on the word it opened, "," / ")" on the word before
    assert render(s.reordered([3, 4, 1, 2, 5, 6])) == "(Twice they met)."
