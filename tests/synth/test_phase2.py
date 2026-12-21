import json
from collections import Counter

import pytest

from scdg.data import load_split
from scdg.synth import phase2
from scdg.synth.languages import LANGUAGES
from scdg.synth.phase2 import Corpus, CorpusConfig, estimate, select_languages, split_of
from scdg.synth.runner import read_jsonl


@pytest.fixture(scope="module")
def table():
    return phase2.load_language_table()


def test_language_table_is_the_registered_sample(table):
    assert len(table) == 50
    assert {r["lang"] for r in table} == set(LANGUAGES)


def test_outcomes(table):
    assert select_languages("all_pass", table)["languages"] == []
    full = select_languages("G1a_or_G3_fails", table)["languages"]
    assert len(full) == 50 and full[0] == "eng"
    with pytest.raises(ValueError):
        select_languages("incomplete", table)


def test_only_g2_plan_is_balanced_and_prioritized(table):
    plan = select_languages("only_G2_fails", table)
    langs = plan["languages"]
    assert len(langs) == 20 and len(set(langs)) == 20 and not plan["shortfall"]
    assert "eng" in langs and "epo" not in langs
    rows = {r["lang"]: r for r in table}
    sov = sum(rows[k]["word_order"] == "SOV" for k in langs)
    aggl = sum(rows[k]["morph_type_prereg"] == "agglutinative" for k in langs)
    priority = sum(rows[k]["word_order"] == "SOV" or rows[k]["morph_type_prereg"] == "agglutinative" for k in langs)
    assert sov == 10 and aggl == 10 and priority == 14
    # no family dominates
    assert max(Counter(rows[k]["glottolog_family"] for k in langs).values()) <= 4
    # deterministic
    assert select_languages("only_G2_fails", table)["languages"] == langs


def test_exclusion_is_replaced_within_cell(table):
    base = select_languages("only_G2_fails", table)
    drop = base["cells"]["sov_aggl"][0]
    alt = select_languages("only_G2_fails", table, exclude=[drop])
    assert drop not in alt["languages"] and len(alt["languages"]) == 20
    assert len(alt["cells"]["sov_aggl"]) == 6


def test_gate_file(tmp_path):
    p = tmp_path / "gates.json"
    p.write_text(json.dumps({"checks": [], "decision": {"outcome": "only_G2_fails"}}))
    assert phase2.outcome_from_gate_file(p) == "only_G2_fails"


def test_split_is_stable_and_proportional():
    s = {"test": 0.10, "dev": 0.05}
    c = Counter(split_of(f"doc_{i:06d}", s) for i in range(20000))
    assert abs(c["test"] / 20000 - 0.10) < 0.01 and abs(c["dev"] / 20000 - 0.05) < 0.01
    assert split_of("doc_000123", s) == split_of("doc_000123", s)


def test_one_line():
    assert phase2.one_line("A: hi.\n\nB:  yes.\r\n") == "A: hi. B: yes."


def test_live_corpus_refuses_evaluation_only_providers(tmp_path, pool):
    cfg = CorpusConfig(name="t", languages=["eng"], spec_filler="nvidia-gemma-4-31b", generator="mock")
    c = Corpus(cfg, pool=pool, root=tmp_path, log=lambda *_: None)
    with pytest.raises(PermissionError):
        c.specs(live=True)


def test_dry_run_assembles_trainer_data(tmp_path, pool):
    langs = ["eng", "hin", "mya", "aii", "jpn"]
    cfg = CorpusConfig(name="t", languages=langs, n_specs=40, spec_filler="mock", generator="mock", workers=2,
                       byte_ratio_check=False, split={"test": 0.2, "dev": 0.1})
    c = Corpus(cfg, pool=pool, root=tmp_path / "run", log=lambda *_: None)
    c.seeds()
    assert c.specs(False)["valid"] == 40
    summ = c.realize(False)
    assert all(v["passed"] == 40 for v in summ["languages"].values()), summ
    out = tmp_path / "synth"
    m = c.assemble(out)
    assert m["kept"] == 40 and sum(m["units"].values()) == 40 and m["units"]["test"] > 0
    ids = None
    for lk in langs:
        for split in ("train", "dev", "test"):
            sp = load_split(out / lk, split)
            assert all(t and "\n" not in t for t in sp.texts)
            if split == "test":
                ids = ids or sp.ids
                assert sp.ids == ids  # line i is the same spec in every language
    assert json.loads((out / "manifest.json").read_text())["arm"] == "synth"


def test_failed_checks_are_regenerated_then_dropped(tmp_path, pool, monkeypatch):
    from scdg.synth import providers

    class LeakyForOneSpec(providers.MockProvider):
        """Hindi realization of doc_000001 always leaks a name slot; the first attempt of doc_000002 too."""

        def complete(self, messages, params=None, meta=None):
            comp = super().complete(messages, params, meta)
            m = meta or {}
            if m.get("stage") == "realize" and m.get("lang") == "hin":
                if m["spec_id"] == "doc_000001" or (m["spec_id"] == "doc_000002" and m["attempt"] == 0):
                    comp.text += " NAME_1"
            return comp

    monkeypatch.setattr(phase2, "make_provider", lambda name, live: LeakyForOneSpec())
    cfg = CorpusConfig(name="t", languages=["eng", "hin"], n_specs=4, spec_filler="mock", generator="mock",
                       max_realize_attempts=3, byte_ratio_check=False)
    c = Corpus(cfg, pool=pool, root=tmp_path / "run", log=lambda *_: None)
    c.seeds()
    c.specs(False)
    c.realize(False)
    st = c.status()
    assert st[("hin", "doc_000001")]["passed"] is None and st[("hin", "doc_000001")]["attempts"] == 3
    assert st[("hin", "doc_000002")]["passed"]["meta"]["attempt"] == 1
    m = c.assemble(tmp_path / "out")
    assert m["kept"] == 3 and m["dropped"] == {"failed_in_some_language": 1}
    # rerunning is a no-op (resumable)
    n = len(read_jsonl(c.realize_path))
    c.realize(False)
    assert len(read_jsonl(c.realize_path)) == n


def test_over_long_units_are_dropped_everywhere(tmp_path, pool):
    cfg = CorpusConfig(name="t", languages=["eng", "mya"], n_specs=6, spec_filler="mock", generator="mock",
                       max_unit_bytes=200, byte_ratio_check=False)
    c = Corpus(cfg, pool=pool, root=tmp_path / "run", log=lambda *_: None)
    c.seeds()
    c.specs(False)
    c.realize(False)
    m = c.assemble(tmp_path / "out")
    assert m["kept"] == 0 and m["dropped"]["over_byte_context"] == 6


def test_estimate_is_within_budget_for_bible_scale(table):
    e = estimate(CorpusConfig(outcome="only_G2_fails"), table=table)
    assert e["n_languages"] == 20
    assert 100_000 < e["english_words_per_language"] < 400_000
    assert e["providers"]["bedrock-gemma-4-26b-a4b"]["usd"] < 100
    full = estimate(CorpusConfig(outcome="G1a_or_G3_fails"), table=table)
    assert full["output_tokens"] > e["output_tokens"]


def test_calibrate():
    rows = [{"status": "ok", "tokens_out": 300, "meta": {"lang": "hin", "spec_id": "a", "sentences": 10}},
            {"status": "ok", "tokens_out": 500, "meta": {"lang": "hin", "spec_id": "b", "sentences": 10}},
            {"status": "error", "meta": {"lang": "hin", "spec_id": "c", "sentences": 10}}]
    assert phase2.calibrate(rows) == {"hin": 40.0}


def test_bakeoff_seeds_unchanged_by_max_sentences(pool):
    from scdg.synth.seeds import sample_seed

    a, b = sample_seed(pool, 7), sample_seed(pool, 7, max_sentences=20)
    assert a == b
    assert sample_seed(pool, 7, max_sentences=12).sentences <= 12


def test_byte_ratio_check_uses_english_of_same_spec(tmp_path, pool):
    cfg = CorpusConfig(name="t", languages=["eng", "mya"], n_specs=3, spec_filler="mock", generator="mock",
                       max_realize_attempts=1, byte_premiums={"mya": 50.0})
    c = Corpus(cfg, pool=pool, root=tmp_path / "run", log=lambda *_: None)
    c.seeds()
    c.specs(False)
    summ = c.realize(False)
    assert summ["languages"]["eng"]["passed"] == 3 and summ["languages"]["mya"]["passed"] == 0
    assert any("byte ratio" in p for p in c.status()[("mya", "doc_000000")]["problems"])
