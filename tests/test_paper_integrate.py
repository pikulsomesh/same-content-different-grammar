"""paper/scripts/integrate_results.py: completeness parsing, verdict -> scenario choice, placeholder filling."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("integrate_results", ROOT / "paper/scripts/integrate_results.py")
ir = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ir)

INTERIM = """# Interim

## Arm completeness

| Group | Arm | Eligible runs | State |
|---|---|---|---|
| Bible, 50 languages | bible | 100 / 300 | **partial, provisional** |
| Bible counterfactual, Turkish fusion (H2b) | bible-cf | 30 / 30 | complete |
| UN 500 MB seeds 1-2 (later) *(later)* | un-500mb | 0 / 22 | not started |

## Runs included
"""


def test_completeness_parses_groups_and_later_marker():
    c = ir.completeness(INTERIM)
    assert c["Bible, 50 languages"] == (100, 300, "partial, provisional")
    assert c["UN 500 MB seeds 1-2 (later)"] == (0, 22, "not started")
    st = ir.State(c)
    assert st.complete(["Bible counterfactual, Turkish fusion (H2b)"])
    assert not st.complete(ir.BIBLE)
    assert st.wrap("H2b", "0.01") == "0.01"
    assert st.wrap("H1", "0.01") == r"\prov{0.01}"


def test_pct_and_ci():
    assert ir.pct(0.0) == r"+0.0\%"
    assert ir.pct(-1.0) == r"$-$50.0\%"
    assert ir.ci([0.0, 1.0], True) == r"[+0.0\%, +100.0\%]"
    assert ir.ci(None) == r"\rr"


def test_h1b_scenario_choice():
    assert ir.h1b_choice({"verdict": "supported", "informative": True})[1] == ["## Scenario 1"]
    assert ir.h1b_choice({"verdict": "supported (level result of unverified sensitivity)"})[1] == ["## Scenario 2"]
    assert ir.h1b_choice({"verdict": "refuted", "refutation_pattern": "cost grows with size (the Arzt et al. pattern)"})[1] == ["## Scenario 3"]
    assert ir.h1b_choice({"verdict": "refuted", "slope_per_doubling": {"ci95": [-0.2, -0.1]}})[1] == ["## Scenario 5"]
    assert ir.h1b_choice({"verdict": "refuted", "slope_per_doubling": {"ci95": [-0.1, 0.1]}})[1] == ["## Scenario 4"]
    assert ir.h1b_choice({"verdict": "inconclusive"})[1] == ["## Scenario 6"]
    assert ir.h1b_choice({}) is None


def test_every_registered_scenario_has_a_paragraph():
    for f, paths in {
        "h1b.md": [[f"## Scenario {i}"] for i in range(1, 7)],
        "h1.md": [["## Supported"], ["## Refuted"], ["## Inconclusive"]],
        "h2.md": [["## Supported"], ["## Refuted"], ["## Inconclusive"]],
        "h2b.md": [["## Supported"], ["## Refuted"], ["## Inconclusive"]],
        "h3.md": [["## Supported"], ["## Refuted"], ["## Inconclusive"]],
        "h4.md": [["## Supported"], ["## Refuted"], ["## Inconclusive"]],
        "gates.md": [[g, v] for g in ("## G1a", "## G2", "## G3") for v in ("### Pass", "### Fail")],
    }.items():
        for p in paths:
            para = ir.scenario_paragraph(f, p)
            assert para and len(para) > 100, (f, p)
            assert ir.scenario_paragraph(f, p, "Abstract sentence") is not None, (f, p)


def test_md_to_tex_fills_named_and_positional_placeholders():
    s = "cost ⟨pct_5⟩ (90% CI ⟨lo, hi⟩) and ⟨pct_shuf⟩ (95% CI ⟨lo, hi⟩); ⟨unknown thing⟩ − ±5%."
    out = ir.md_to_tex(s, {"pct_5": "+1.0\\%", "pct_shuf": "+20.0\\%"},
                       {"pct_5": ("[A90]", "[A95]"), "pct_shuf": ("[B90]", "[B95]")})
    assert "+1.0\\% (90\\% CI [A90])" in out
    assert "+20.0\\% (95\\% CI [B95])" in out
    assert r"\result{unknown thing}" in out
    assert "$-$" in out and r"$\pm$" in out
    assert all(ord(c) < 128 for c in out)


def test_writer_pending_and_verdict(tmp_path):
    summary = {"n_runs": 10, "gates": {"checks": []},
               "confirmatory": {"status": "ok", "H2b": {"primary": {"est": 0.01, "ci90": [-0.01, 0.03],
                                                                    "ci95": [-0.02, 0.04], "p_tost": 0.001,
                                                                    "verdict": "supported"}}}}
    w = ir.Writer(summary, ir.State(ir.completeness(INTERIM)), tmp_path, "test")
    w.all_paragraphs()
    assert w.files["para_h1b.tex"].startswith(r"\pending{H1b")
    h2b = w.files["para_h2b.tex"]
    assert "verdict 'supported'" in h2b and r"\provnote" not in h2b  # H2b group complete
    rows = w.table_rows()
    assert r"+0.7\%" in rows and "supported" in rows


def test_nonzero_note_flags_equivalent_but_nonzero():
    note = ir.nonzero_note([("SOV: ", {"est": 0.039, "ci95": [0.03, 0.048]}), ("VSO: ", {"est": 0.0, "ci95": [-0.01, 0.01]})])
    assert "SOV: +2.7" in note and "excludes zero" in note and "VSO" not in note
    assert ir.nonzero_note([("", {"est": 0.1, "ci95": [0.08, 0.12]})]) == ""  # outside the bounds: the verdict says it
    reach = ir.nonzero_note([("H1: ", {"est": 0.092, "ci95": [0.02, 0.17]})])
    assert "not one of at least 5" in reach and "outside" in reach
    wide = ir.nonzero_note([("H1: ", {"est": 0.03, "ci95": [-0.05, 0.11]})])
    assert "includes zero" in wide
