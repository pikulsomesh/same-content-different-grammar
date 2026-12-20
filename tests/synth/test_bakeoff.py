import json

from scdg.synth.bakeoff import Bakeoff, BakeoffConfig, select
from scdg.synth.runner import read_jsonl


def test_dry_run_end_to_end(tmp_path, pool):
    cfg = BakeoffConfig(name="t", n_specs=6, languages=["hin", "mya", "eng"],
                        candidates=["nvidia-gemma-4-31b", "bedrock-gemma-4-31b"], extractor="mock", workers=2)
    b = Bakeoff(cfg, pool=pool, root=tmp_path, log=lambda *_: None)
    b.seeds()
    summary = b.specs(live=False)
    assert summary["valid"] == 6
    for c in cfg.candidates:
        b.realize(c, live=False)
    b.check()
    b.extract(live=False)
    p = b.export_batch("judge")
    assert len(read_jsonl(p)) == 6 * 3 * 2
    b.judge_with("mock", live=False)
    rep = b.report()
    assert len(rep["table"]) == 6
    assert rep["decision"]["winner"] in cfg.candidates
    assert all(r["roundtrip"] == 1.0 and r["check_pass"] == 1.0 for r in rep["table"])
    rows = read_jsonl(tmp_path / "realize_bedrock-gemma-4-31b.jsonl")
    assert {r["provider"] for r in rows} == {"bedrock-gemma-4-31b"} and not any(r["live"] for r in rows)
    assert (tmp_path / "report.md").read_text().startswith("# Generator bake-off")


def test_specs_retry_invalid_then_give_up(tmp_path, pool, monkeypatch):
    from scdg.synth import providers

    class Broken(providers.MockProvider):
        def complete(self, messages, params=None, meta=None):
            c = super().complete(messages, params, meta)
            c.text = json.dumps({"id": "doc_000000"})
            return c

    monkeypatch.setattr("scdg.synth.bakeoff.make_provider", lambda name, live: Broken())
    cfg = BakeoffConfig(name="t", n_specs=2, max_spec_attempts=3)
    b = Bakeoff(cfg, pool=pool, root=tmp_path, log=lambda *_: None)
    s = b.specs()
    assert s["valid"] == 0 and len(s["invalid_seeds"]) == 2
    assert len(read_jsonl(tmp_path / "specs_raw.jsonl")) == 6


def _row(c, l, q, lid=1.0, chk=1.0, rt=0.9):
    return {"candidate": c, "lang": l, "quality": q, "langid_ok": lid, "script_ok": 1.0, "check_pass": chk,
            "roundtrip": rt}


def test_selection_rule():
    rule = {"min_langid_ok": 0.9, "min_check_pass": 0.8, "tie_margin": 0.1}
    langs = ["a", "b"]
    t = [_row("x", "a", 4.5), _row("x", "b", 3.0),          # best mean but a weak language
         _row("y", "a", 4.0), _row("y", "b", 3.45),         # within margin, better worst case
         _row("z", "a", 5.0), _row("z", "b", 5.0, lid=0.5)]  # fails language ID
    d = select(t, langs, rule)
    assert d["winner"] == "y"
    assert not d["candidates"]["z"]["eligible"]
