import numpy as np
import pandas as pd
import pytest

from scdg.analysis import gates


def _runs(values: dict, arm="bible", tok="bpe"):
    """values: lang -> list of per-seed mean_log2_bits."""
    return pd.DataFrame([dict(arm=arm, lang=l, tokenizer=tok, seed=s, mean_log2_bits=v)
                         for l, vs in values.items() for s, v in enumerate(vs)])


def test_g1a_takes_the_minimum_over_six_seed_pairs():
    good = {f"l{i}": [i, i + 0.01, i - 0.01] for i in range(10)}
    swapped = {f"l{i}": [i, i, i] for i in range(10)}
    swapped["l0"], swapped["l9"] = [0, 0, 9.5], [9, 9, -1]  # seed 2 reverses two languages
    runs = pd.concat([_runs(good), _runs(swapped, tok="byte")])
    g1a, g1b = gates.g1(runs)
    assert len(g1a["components"]) == 6
    assert g1a["value"] == pytest.approx(min(g1a["components"].values()))
    assert g1a["value"] < 0.9 and g1a["passed"] is False
    assert g1b["reported_only"] and g1b["passed"] is None


def test_g1a_incomplete_without_both_tokenizers():
    g1a, _ = gates.g1(_runs({f"l{i}": [i, i, i] for i in range(5)}))
    assert g1a["passed"] is None and "incomplete" in g1a["status"]


def test_g2_gate_is_un_six_and_opensubtitles_is_reported():
    small6 = {f"l{i}": [i, i + 0.1, i - 0.1] for i in range(6)}
    big6 = {f"l{i}": [i, i, i] for i in range(6)}
    big6["l1"], big6["l3"] = [3, 3, 3], [1, 1, 1]  # one distance-2 swap: rho = 0.77 with six languages
    small10 = {f"l{i}": [i, i, i] for i in range(10)}
    big10 = dict(small10, l3=[5, 5, 5], l5=[3, 3, 3])
    runs = pd.concat([_runs(small6, "un-5mb"), _runs(big6, "un-500mb"), _runs(small10, "os-5mb"),
                      _runs(big10, "os-smax")])
    g = gates.g2(runs, n_boot=50)
    assert g["value"] == pytest.approx(1 - 6 * 8 / (6 * 35))  # 0.771, as the prereg says
    assert g["passed"] is False
    assert g["secondary_opensubtitles"]["rho"] == pytest.approx(1 - 6 * 8 / (10 * 99))  # 0.952
    assert gates.g2(_runs(small6, "os-5mb"), n_boot=5)["passed"] is None


def test_g1_ignores_counterfactual_runs_in_the_bible_arm():
    nat = {f"l{i}": [i, i, i] for i in range(5)}
    runs = pd.concat([_runs(nat), _runs(nat, tok="byte"), _runs({"l0-cf-sov": [99, -99, 0]})])
    runs["variant"] = runs["lang"].str.split("-cf-").str[1]
    assert gates.g1(runs)[0]["value"] == pytest.approx(1.0)


def test_g2_provisional_with_seed_zero_only_at_500mb():
    small = {f"l{i}": [i, i + 3, i - 3] for i in range(6)}  # seeds 1 and 2 would scramble the ranking
    big = {f"l{i}": [i] for i in range(6)}
    g = gates.g2(pd.concat([_runs(small, "un-5mb"), _runs(big, "un-500mb")]), n_boot=20)
    assert g["provisional"] is True and "provisional" in g["status"]
    assert g["value"] == pytest.approx(1.0)  # seed-0 rankings only
    assert g["primary"]["boot_ci"] is None


def test_g3_translation_share():
    base = _runs({"a": [0.0] * 3, "b": [1.0] * 3, "c": [2.0] * 3})
    xt = _runs({"a__t2": [0.2] * 3, "b__t2": [1.0] * 3}, arm="bible-xt")
    g = gates.g3(pd.concat([base, xt]), pd.DataFrame({"lang": ["a", "b", "c"]}))
    v_tr = np.mean([np.var([0.2, 0.0], ddof=1), 0.0])
    assert g["value"] == pytest.approx(v_tr / (v_tr + 1.0))
    assert g["passed"] is True
    assert gates.g3(base, pd.DataFrame({"lang": ["a"]}))["passed"] is None


@pytest.mark.parametrize("g1a,g2,g3,outcome", [
    (True, True, True, "all_pass"),
    (True, False, True, "only_G2_fails"),
    (False, True, True, "G1a_or_G3_fails"),
    (True, False, False, "G1a_or_G3_fails"),
    (False, None, True, "G1a_or_G3_fails"),
    (True, None, True, "incomplete"),
])
def test_decision_table(g1a, g2, g3, outcome):
    checks = [dict(gate="G1a", passed=g1a), dict(gate="G1b", passed=None), dict(gate="G2", passed=g2),
              dict(gate="G3", passed=g3)]
    assert gates.decide(checks)["outcome"] == outcome


def test_gates_on_fake_tree(loaded):
    res, langs = loaded
    out = gates.run_gates(res.runs, langs, n_boot=50)
    by = {c["gate"]: c for c in out["checks"]}
    assert by["G1a"]["passed"] and by["G1a"]["value"] > 0.9
    assert by["G2"]["status"] == "ok" and by["G2"]["n_langs"] == 6  # eng-cf-* runs in un-* are not languages
    assert by["G2"]["secondary_opensubtitles"]["n_langs"] == 10
    assert by["G3"]["passed"] and by["G3"]["n_langs_with_extra"] == 7
    assert out["decision"]["outcome"] == "all_pass"


def _tree_with_rerun(fake_tree, tmp_path, rerun_fails=False, extra_seed_without_failure=False):
    """Copy of the fake tree where bible/eng/bpe/seed1 stopped early (non-finite loss) and seed 3 is its rerun."""
    import shutil

    root, langs, _ = fake_tree
    new = tmp_path / "results"
    shutil.copytree(root, new)
    cell = new / "bible" / "eng" / "bpe"
    shutil.copytree(cell / "seed1", cell / "seed3")
    (cell / "seed1" / "verse_bits.tsv").unlink()
    if rerun_fails:
        (cell / "seed3" / "verse_bits.tsv").unlink()
    if extra_seed_without_failure:
        shutil.copytree(new / "bible" / "fra" / "bpe" / "seed2", new / "bible" / "fra" / "bpe" / "seed3")
    return new, langs


def test_rerun_seed_replaces_failed_run(fake_tree, tmp_path):
    from scdg.analysis.load import load_results

    root, _ = _tree_with_rerun(fake_tree, tmp_path, extra_seed_without_failure=True)
    with pytest.warns(UserWarning, match="replaced by rerun seed 3"):
        res = load_results(root)
    bible = res.runs[(res.runs["arm"] == "bible") & res.runs["variant"].isna()]
    assert sorted(bible.loc[(bible["lang"] == "eng") & (bible["tokenizer"] == "bpe"), "seed"]) == [0, 2, 3]
    assert sorted(bible.loc[(bible["lang"] == "fra") & (bible["tokenizer"] == "bpe"), "seed"]) == [0, 1, 2]
    assert bible.groupby(["lang", "tokenizer"]).size().eq(3).all()
    a = res.all_runs.set_index(["arm", "lang", "tokenizer", "seed"])
    assert a.loc[("bible", "eng", "bpe", 3), "replaces_seed"] == 1
    assert "not used" in a.loc[("bible", "fra", "bpe", 3), "status"]
    assert not res.items[(res.items["lang"] == "eng") & (res.items["arm"] == "bible")
                         & (res.items["tokenizer"] == "bpe")]["seed"].eq(1).any()
    g1a = gates.g1(res.runs)[0]
    assert len(g1a["components"]) == 6 and g1a["status"] == "ok"  # 3 pairs per tokenizer, not C(4, 2) = 6 for bpe


def test_failed_rerun_marks_language_failed_and_keeps_it_in_report(fake_tree, tmp_path):
    from scdg.analysis import pipeline

    root, langs = _tree_with_rerun(fake_tree, tmp_path, rerun_fails=True)
    with pytest.warns(UserWarning, match="language failed"):
        s = pipeline.run(root, langs, tmp_path / "out", n_boot=20, make_figures=False, confirmatory=False)
    assert {"arm": "bible", "lang": "eng", "tokenizer": "bpe"} in s["failed_languages"]
    runs = pd.read_csv(tmp_path / "out" / "tables" / "runs.csv")
    eng = runs[(runs["arm"] == "bible") & (runs["lang"] == "eng") & (runs["tokenizer"] == "bpe")]
    assert len(eng) == 4 and eng["lang_failed"].all() and not eng["included"].any()
    report = (tmp_path / "out" / "report.md").read_text()
    assert "Failed languages" in report and "eng (bible, bpe)" in report
    rank_rows = [l for l in report.splitlines() if l.startswith("| eng |")]
    assert rank_rows and "failed" in rank_rows[0]
