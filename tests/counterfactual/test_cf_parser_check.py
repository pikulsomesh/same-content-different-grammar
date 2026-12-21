from scdg.counterfactual import parser_check as pc


def _as_pred(sent):
    return [{"lemma": w.lemma, "upos": w.upos, "xpos": w.xpos, "feats": w.feats, "head": w.head,
             "deprel": w.deprel} for w in sent.words]


def test_perfect_parser_agrees_everywhere(eng, hin):
    for lang, gold in (("eng", eng), ("hin", hin)):
        pred = [pc.with_predicted(s, _as_pred(s)) for s in gold]
        s = pc.attachment_scores(gold, pred)
        assert s["uas"] == s["las"] == s["upos"] == 1.0
        rows = pc.compare_variants(lang, gold, pred)
        assert rows and all(r["agreement"] == 1.0 for r in rows)
        assert all(r["coverage_gold"] == r["coverage_pred"] for r in rows)
        ident = next(r for r in rows if r["variant"] == "identity")
        assert ident["coverage_gold"] == 0.0 and ident["agreement_changed"] is None


def test_parser_error_lowers_agreement(eng):
    gold = eng
    pred = []
    for s in gold:
        p = _as_pred(s)
        for w in p:  # relabel every subject as an object: case marking now differs
            if w["deprel"].startswith("nsubj"):
                w["deprel"] = "obj"
        pred.append(pc.with_predicted(s, p))
    scores = pc.attachment_scores(gold, pred)
    assert scores["uas"] == 1.0 and scores["las"] < 1.0
    rows = {r["variant"]: r for r in pc.compare_variants("eng", gold, pred)}
    assert rows["identity"]["agreement"] == 1.0
    assert rows["case_pron"]["agreement"] < 1.0  # subject now gets the object suffix
    report = pc.markdown_report({"eng": scores}, list(rows.values()), {"stanza": "test", "ud": ["fixture"]})
    assert "| eng | sov |" in report


def test_with_predicted_checks_length(eng):
    import pytest

    with pytest.raises(ValueError):
        pc.with_predicted(eng[0], _as_pred(eng[0])[:-1])
