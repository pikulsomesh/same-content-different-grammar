"""Bible vs synthetic arm agreement rule (prereg section 2; scdg.analysis.replication)."""

import json

from scdg.analysis import replication


def _summary(d, verdicts, est=None, outcome="G1a_or_G3_fails"):
    est = est or {}
    conf = {"status": "ok"}
    for h, v in verdicts.items():
        conf[h] = {"verdict": v, "primary": {"est": est.get(h, 0.01)}}
    d.mkdir(parents=True, exist_ok=True)
    (d / "summary.json").write_text(json.dumps({"confirmatory": conf, "gates": {"decision": {"outcome": outcome}},
                                                "n_langs": {"synth": 50}}))
    return d


def _status(res, h):
    return next(r for r in res["hypotheses"] if r["hypothesis"] == h)["status"]


def test_rule(tmp_path):
    b = _summary(tmp_path / "b", {"H1": "supported", "H2": "refuted", "H3": "supported", "H2b": "refuted",
                                  "H4": "supported"}, est={"H2": 0.2, "H2b": 0.1})
    s = _summary(tmp_path / "s", {"H1": "supported", "H2": "refuted", "H3": "inconclusive", "H2b": "refuted",
                                  "H4": "not run"}, est={"H2": 0.15, "H2b": -0.1})
    res = replication.compare(b, s, tmp_path / "out")
    assert _status(res, "H1") == "supported (both arms)"
    assert _status(res, "H2") == "refuted (both arms)"
    assert _status(res, "H3") == "arms disagree"
    assert _status(res, "H2b") == "arms disagree"          # both refuted, opposite signs
    assert _status(res, "H4").startswith("provisional")   # no synthetic counterfactual runs
    assert res["synthetic_required"] is True
    assert "H1b" in res["outside"]
    assert (tmp_path / "out" / "replication.md").read_text().count("| H") == 6


def test_no_synthetic_build_is_provisional(tmp_path):
    b = _summary(tmp_path / "b", {"H1": "supported", "H2": "inconclusive", "H3": "refuted", "H2b": "supported",
                                  "H4": "inconclusive"})
    res = replication.compare(b, None)
    assert all(r["status"].startswith("provisional") for r in res["hypotheses"])
    assert "No synthetic-arm build yet" in (b / "replication.md").read_text()


def test_both_inconclusive(tmp_path):
    b = _summary(tmp_path / "b", {"H1": "inconclusive"})
    s = _summary(tmp_path / "s", {"H1": "inconclusive"})
    assert _status(replication.compare(b, s, tmp_path / "o"), "H1") == "inconclusive (both arms)"
