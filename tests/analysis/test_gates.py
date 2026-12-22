from pathlib import Path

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
    # variance components: the spread of single-translation language means (1.0) also contains v_tr
    assert g["value"] == pytest.approx(v_tr / (v_tr + (1.0 - v_tr)))
    assert g["share_naive"] == pytest.approx(v_tr / (v_tr + 1.0))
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


def _complete_tree(langs, xt_langs):
    """Bible arm (3 seeds x 2 tokenizers, perfectly stable) and one extra translation per G3 language."""
    vals = {l: [float(i)] * 3 for i, l in enumerate(langs)}
    xt = {f"{l}__t2": [float(langs.index(l)) + 0.01] * 3 for l in xt_langs}
    return pd.concat([_runs(vals), _runs(vals, tok="byte"), _runs(xt, arm="bible-xt")]).assign(variant=None)


def test_registered_sample_from_the_data_tables():
    reg = gates.registered_sample(Path(__file__).resolve().parents[2])
    assert len(reg["G1a"]) == 50 and "epo" in reg["G1a"]
    assert reg["G3"] == sorted(["eng", "spa", "hin", "tam", "vie", "swh", "cmn", "ind"])


def test_partial_tree_cannot_pass_the_gate():
    """A 3-language tree with one extra translation used to give G1a ok, G3 ok and 'all_pass'."""
    reg = {"G1a": [f"l{i}" for i in range(50)], "G3": [f"l{i}" for i in range(8)]}
    runs = _complete_tree(["l0", "l1", "l2"], ["l0"])
    un = pd.concat([_runs({f"u{i}": [i] * 3 for i in range(6)}, a) for a in gates.G2_PRIMARY]).assign(variant=None)
    out = gates.run_gates(pd.concat([runs, un]), pd.DataFrame({"lang": ["l0", "l1", "l2"]}), n_boot=10,
                          registered=reg)
    by = {c["gate"]: c for c in out["checks"]}
    assert by["G1a"]["status"].startswith("incomplete") and by["G1a"]["passed"] is None
    assert "3 of 50" in by["G1a"]["status"] and len(by["G1a"]["missing_langs"]) == 47
    assert by["G3"]["status"].startswith("incomplete") and by["G3"]["passed"] is None
    assert "1 of 8" in by["G3"]["status"]
    assert out["decision"]["outcome"] == "incomplete"


def test_complete_registered_tree_is_decided():
    langs = [f"l{i}" for i in range(10)]
    reg = {"G1a": langs, "G3": langs[:8]}
    runs = _complete_tree(langs, langs[:8])
    g1a = gates.g1(runs, expected_langs=reg["G1a"])[0]
    g3 = gates.g3(runs, pd.DataFrame({"lang": langs}), expected_langs=reg["G3"])
    assert g1a["status"] == "ok" and g1a["passed"] is True
    assert g3["status"] == "ok" and g3["passed"] is True


def test_decide_never_passes_an_incomplete_check():
    checks = [dict(gate="G1a", passed=True, status="incomplete: 3 of 50 registered languages"),
              dict(gate="G2", passed=True, status="ok"), dict(gate="G3", passed=True, status="ok")]
    assert gates.decide(checks)["outcome"] == "incomplete"


def test_residualized_g1a_removes_space_separation():
    """The registered writing block includes space separation: residualized G1a must remove its effect."""
    rng = np.random.default_rng(0)
    n = 24
    langs = pd.DataFrame({"lang": [f"l{i}" for i in range(n)], "byte_premium": 1 + rng.uniform(0, 0.01, n),
                          "script_type": ["alphabet", "abugida"] * (n // 2), "space_separated": [0, 0, 1, 1] * (n // 4)})
    ss = langs.set_index("lang")["space_separated"]
    vals = {l: [5.0 * ss[l] + e for e in rng.normal(0, 1, 3)] for l in langs["lang"]}  # seeds agree only via spacing
    runs = pd.concat([_runs(vals), _runs(vals, tok="byte")]).assign(variant=None)
    r = gates.residualized(runs, langs)
    assert "space separation" in r["G1a"]["residualized_on"]
    assert r["G1a"]["value"] < 0.5  # with spacing left in the residuals, every seed pair would agree (rho ~0.8)


def test_residualized_g2_space_separation_only_without_singleton_levels():
    langs = pd.DataFrame({"lang": [f"u{i}" for i in range(6)], "byte_premium": [1.0, 1.1, 1.2, 1.3, 1.4, 1.5],
                          "script_type": "alphabet", "space_separated": [0, 1, 1, 1, 1, 1]})
    un = pd.concat([_runs({f"u{i}": [i, i, i] for i in range(6)}, a) for a in gates.G2_PRIMARY]).assign(variant=None)
    r = gates.residualized(un, langs)["G2"]
    assert r["residualized_on"].startswith("log byte premium (space separation left out")
    langs["space_separated"] = [0, 0, 1, 1, 1, 1]
    assert gates.residualized(un, langs)["G2"]["residualized_on"] == "log byte premium + space separation"


def test_g2_incomplete_until_all_six_un_languages_exist():
    """A rho over fewer than the six UN languages is not the registered gate statistic."""
    small = {f"l{i}": [i, i, i] for i in range(6)}
    big = {f"l{i}": [i] for i in range(4)}  # 500 MB seed 0 for four languages only
    g = gates.g2(pd.concat([_runs(small, "un-5mb"), _runs(big, "un-500mb")]), n_boot=5)
    assert g["passed"] is None and g["status"].startswith("incomplete")
    assert gates.decide([dict(gate="G1a", passed=True), g, dict(gate="G3", passed=True)])["outcome"] == "incomplete"


def test_g2_stays_provisional_until_all_registered_seeds():
    """Two of three seeds at 500 MB is still the seed-0 comparison (prereg: recomputed when seeds 1-2 finish)."""
    small = {f"l{i}": [i, i, i] for i in range(6)}
    big = {f"l{i}": [i, 10 - i] for i in range(6)}  # seed 1 would reverse the ranking
    g = gates.g2(pd.concat([_runs(small, "un-5mb"), _runs(big, "un-500mb")]), n_boot=5)
    assert g["provisional"] is True and g["value"] == pytest.approx(1.0)
