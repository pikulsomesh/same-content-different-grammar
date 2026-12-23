"""The handoff verdict register lists every verdict, negative ones first, and the bundle checks find stale stamps."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "handoff"))

import build_bundle
import verdicts


def _interim(tmp_path: Path) -> Path:
    d = tmp_path / "interim"
    (d / "analysis").mkdir(parents=True)
    (d / "interim.json").write_text(json.dumps({"generated": "2027-01-02 10:00 UTC", "main_sha": "abc",
                                                "n_included": 3, "gate": "G1a_or_G3_fails"}))
    (d / "INTERIM.md").write_text("# x\n\n## Arm completeness\n\n| a | b |\n|---|---|\n| bible | 3 / 3 |\n\n## Next\n")
    conf = {
        "H1": {"claim": "c1", "verdict": "inconclusive",
               "primary": {"est": 0.09, "ci95": [-0.01, 0.19], "p_tost": 0.6, "verdict": "inconclusive"},
               "secondary": {"unadjusted": {"est": 0.1, "ci95": [0.02, 0.18], "verdict": "refuted"}}},
        "H2b": {"claim": "c2", "verdict": "supported", "primary": {"est": 0.01, "verdict": "supported"}},
        "H4": {"verdict": "inconclusive", "transforms": [{"base": "eng", "variant": "sov", "verdict": "no"}]},
        "H1b": {"verdict": "not run", "reason": "no runs"},
    }
    (d / "analysis" / "confirmatory.json").write_text(json.dumps(conf))
    gates = {"gates": {"checks": [{"gate": "G3", "question": "q", "value": 0.4, "threshold": 0.2, "passed": False,
                                   "status": "ok"}], "decision": {"outcome": "G1a_or_G3_fails", "action": "a"}}}
    (d / "analysis" / "summary.json").write_text(json.dumps(gates))
    return d


def test_register_lists_every_verdict(tmp_path):
    text = verdicts.build(_interim(tmp_path))
    assert "2027-01-02 10:00 UTC" in text
    assert "| G3 | q | 0.400 | 0.200 | **failed** | ok |" in text
    assert "| H1b | not run | no runs |" in text
    neg = text.split("## Every component not supported")[1].split("## Components supported")[0]
    assert "H1 / secondary / unadjusted | refuted" in neg
    assert "H4 / transforms / eng-sov | no" in neg
    assert "H2b / primary" not in neg
    assert "| bible | 3 / 3 |" in text


def test_stamp_and_paths(tmp_path):
    doc = tmp_path / "n.md"
    doc.write_text("**As of:** interim build of 2026-12-22 20:47 UTC from main `x`")
    assert build_bundle.stamp_of(doc) == "2026-12-22 20:47 UTC"
    assert build_bundle.stamp_of(ROOT / "docs" / "NEGATIVE_RESULTS.md")
    assert build_bundle.missing_paths() == []
