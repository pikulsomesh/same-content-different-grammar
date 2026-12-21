"""Known-effect recovery checks for the registered models (independent statistical review, Dec 2026).

Each test writes model-ready tables with a planted effect straight into the format ``scdg.analysis.export``
produces, runs ``confirmatory.R`` on them, and checks that the registered model recovers the effect (or its
absence). The language structure is the real confirmatory sample (49 languages, typology table), so the
word-order / writing-system confound in the sample is the one the registered model must handle.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scdg.analysis import export, gates, rstats
from scdg.analysis.load import registered_runs

REPO = Path(__file__).resolve().parents[2]
R = pytest.mark.skipif(not rstats.r_available(), reason="Rscript with lme4/lmerTest not installed")


def _spec(files, kinds=None, blocks=None, n_boot=10, **kw):
    spec = dict(baselines=[], sesoi=export.SESOI, speed_sesoi_frac=export.SPEED_SESOI_FRAC,
                positive_control=export.POSITIVE_CONTROL, alpha=0.05, n_boot=n_boot, seed=0,
                primary_tokenizer="bpe", control_tokenizer="byte", blocks=blocks or {}, kinds=kinds or {},
                controls=[], transforms={}, identity=export.IDENTITY, quality_risk_langs=[], files=files,
                bp_from_bible_langs=[], goldfish_bible_langs=[], pre1950_langs=[], morph_low_confidence_langs=[],
                coding_sensitivity=[])
    spec.update(kw)
    return spec


def _run_r(d: Path) -> dict:
    out = d / "out.json"
    p = subprocess.run(["Rscript", str(rstats.R_SCRIPT), str(d), str(out)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(out.read_text())


def _language_table() -> tuple[pd.DataFrame, dict]:
    from scdg.analysis import languages

    if not (REPO / "typology/data/features_coded.csv").exists():
        pytest.skip("typology tables not in this checkout")
    t = languages.build(REPO)
    t = t[~t["lang"].isin(export.EXCLUDE_CONFIRMATORY)].reset_index(drop=True)
    lt, kinds, _ = export.language_predictors(t)
    return lt, kinds


def _bible(d: Path, rng, beta_sov=0.0, b_bp=0.5, abugida=0.15, sd_lang=0.04, sd_fam=0.03, n_verse=30, seeds=3,
           n_boot=10, center_within_family=False):
    """Verse-level log2 bits with SOV entangled with script (as in the real sample) and a planted SOV effect.

    ``center_within_family`` makes language effects sum to zero within each family (and zero in singleton families),
    so the family variance is estimated at the boundary: a singular fit.
    """
    lt, kinds = _language_table()
    fams = lt["family"].unique()
    u_fam = dict(zip(fams, rng.normal(0, sd_fam, len(fams))))
    u_lang = pd.Series(rng.normal(0, sd_lang, len(lt)), index=lt.index)
    if center_within_family:
        u_lang = u_lang - u_lang.groupby(lt["family"]).transform("mean")
    mu = (8 + beta_sov * (lt["word_order3"] == "SOV") + b_bp * lt["log_bp"] + abugida * (lt["script_type"] == "abugida")
          + lt["family"].map(u_fam) + u_lang).to_numpy()
    verse = rng.normal(0, 0.3, n_verse)
    rows = []
    for i, lang in enumerate(lt["lang"]):
        vl = rng.normal(0, 0.12, n_verse)  # verse x language: shared by the seeds of one language
        for s in range(seeds):
            rows.append(pd.DataFrame(dict(tokenizer="bpe", lang=lang, seed=s, verse=np.arange(n_verse),
                                          y=mu[i] + verse + vl + rng.normal(0, 0.01) + rng.normal(0, 0.05, n_verse))))
    v = pd.concat(rows).merge(lt, on="lang")
    v.to_csv(d / "v.csv", index=False)
    v.groupby("lang", as_index=False)["y"].mean().merge(lt, on="lang").to_csv(d / "l.csv", index=False)
    blocks = {"writing": ["log_bp", "script_type"]}
    (d / "spec.json").write_text(json.dumps(_spec({"verses_bpe": "v.csv", "languages_bpe": "l.csv"},
                                                  kinds={k: kinds[k] for k in ("log_bp", "script_type")},
                                                  blocks=blocks, n_boot=n_boot)))


@R
@pytest.mark.parametrize("beta", [0.0, 0.15])
def test_h1_recovers_word_order_effect_despite_script_confound(tmp_path, beta):
    _bible(tmp_path, np.random.default_rng(11), beta_sov=beta, n_boot=199)
    h1 = _run_r(tmp_path)["H1"]
    # Registered robustness: wild cluster bootstrap-t at family level (Rademacher), on language means
    wb = h1["robustness"]["bootstrap_lofo"]["wild_cluster"]
    assert wb["n_boot"] == 199 and wb["n_families"] == 17 and "Rademacher" in wb["method"]
    assert wb["ci95"][0] < beta < wb["ci95"][1] and wb["ci90"][0] >= wb["ci95"][0]
    assert 0 <= wb["p_wild"] <= 1
    if beta > 0:
        assert wb["ci95"][0] > 0
    p, unadj = h1["primary"], h1["secondary"]["unadjusted"]
    assert p["ci95"][0] < beta < p["ci95"][1]
    # Satterthwaite df are set by the ~49 languages, not by the thousands of verse rows
    assert p["df"] < 49
    # Without the writing-system block the SOV coefficient absorbs the script effect (the confound PR 30 fixed)
    assert unadj["est"] - beta > 0.1
    assert p["verdict"] == ("supported" if beta == 0 else "refuted")


def _cf(d: Path, rng, d_auc=0.0, d_final=0.0, sd_run_auc=0.05, seeds=5, n_verse=40):
    """Counterfactual arm: identity + sov, per-verse normalized AUC with a run-level shift."""
    v_y, v_a = rng.normal(0, 0.3, n_verse), rng.normal(0, 0.3, n_verse)
    rows = []
    for var in ("identity", "sov"):
        for s in range(seeds):
            shift = var == "sov"
            rows.append(pd.DataFrame(dict(
                tokenizer="bpe", base="eng", variant=var, seed=s, verse=np.arange(n_verse),
                y=8 + d_final * shift + v_y + rng.normal(0, 0.01) + rng.normal(0, 0.05, n_verse),
                auc=3 + d_auc * shift + v_a + rng.normal(0, sd_run_auc) + rng.normal(0, 0.1, n_verse))))
    pd.concat(rows).to_csv(d / "cf.csv", index=False)
    (d / "spec.json").write_text(json.dumps(_spec({"cf_verses": "cf.csv"}, transforms={"eng/sov": "confirmatory"})))


@R
def test_h4_speed_effect_recovered_and_run_level_variance_in_the_se(tmp_path):
    (tmp_path / "a").mkdir()
    _cf(tmp_path / "a", np.random.default_rng(3), d_auc=0.4)
    t = _run_r(tmp_path / "a")["H4"]["transforms"][0]
    assert t["converges"] and t["speed_effect"]
    assert t["step2"]["ci_holm"][0] < 0.4 < t["step2"]["ci_holm"][1]
    # The run-level term: 5 seeds per variant, run SD 0.05 -> SE of the difference about 0.05 * sqrt(2/5) = 0.032.
    # Treating the 40 verses x 5 seeds as independent replicates would give an SE near 0.1 * sqrt(2/200) = 0.01.
    assert t["step2"]["se"] > 0.02
    assert t["step2"]["df"] < 10


def _un(d: Path, rng, effects: dict, sizes=((5, 3), (50, 3), (500, 1)), only=None, n_doc=30, sd_run=0.04):
    """UN English documents: variant -> planted log2 effect (a number, or a dict size -> number)."""
    docs = np.arange(n_doc)
    d_doc = rng.normal(0, 0.3, n_doc)
    rows = []
    for size, n_seeds in sizes:
        for var, eff in effects.items():
            if only and var in only and size not in only[var]:
                continue
            e = eff.get(size, 0.0) if isinstance(eff, dict) else eff
            for s in range(n_seeds):
                rows.append(pd.DataFrame(dict(size_mb=size, variant=var, seed=s, document=docs,
                                              y=9 - 0.3 * np.log2(size) + e + d_doc + rng.normal(0, sd_run)
                                              + rng.normal(0, 0.02, n_doc))))
    pd.concat(rows).to_csv(d / "un.csv", index=False)
    h1b = dict(primary=export.H1B_PRIMARY, secondary=export.H1B_SECONDARY, doses=export.POSITIVE_CONTROL_DOSES,
               dose_at_largest=export.H1B_DOSE_AT_LARGEST, parse_noise=export.PARSE_NOISE)
    (d / "spec.json").write_text(json.dumps(_spec({"un_cf": "un.csv"}, h1b=h1b)))


@R
def test_h1b_positive_control_with_one_seed_borrows_run_variance(tmp_path):
    _un(tmp_path, np.random.default_rng(5),
        {"identity": 0.0, "xov": 0.0, "sov": 0.0, "localshuffle": 0.36, "localshuffle_p25": 0.105},
        only={"localshuffle_p25": (5, 50)}, sd_run=0.015)
    h = _run_r(tmp_path)["H1b"]
    assert h["primary_variant"] == "xov" and [r["size_mb"] for r in h["per_size"]] == [5, 50, 500]
    pc = h["positive_control"]
    by = {x["size_mb"]: x for x in pc["per_size"]}
    full = [r for r in by[500]["doses"] if r["variant"] == "localshuffle"][0]
    assert full["provisional"] is True and full["n_seeds"] == 1 and "joint model" in full["note"]
    assert full["ci95"][0] < 0.36 < full["ci95"][1]
    # Run SD 0.015 -> the contrast's SE is about 0.015 * sqrt(2) = 0.021 (estimated from few runs), well above the
    # document-level 0.02 * sqrt(2/30) = 0.005 that a one-seed model without run variance reports
    assert full["se"] > 0.01
    # Registered dose rule: p = 0.25 (0.105 log2) is in [+SESOI, +2 SESOI] with a CI excluding 0 at 5 and 50 MB;
    # p = 1 (0.36) overshoots the window. 500 MB has no p = 0.25 run, so its sensitivity is inferred.
    assert by[5]["shown"] is True and by[50]["shown"] is True
    assert by[500]["basis"] == "inferred from the smaller sizes" and by[500]["shown"] is True
    assert not [r for r in by[5]["doses"] if r["variant"] == "localshuffle"][0]["in_window"]
    assert pc["pass"] is True and h["informative"] is True
    assert "est" in pc["slope_per_doubling"] and pc["slope_per_doubling"]["variant"] == "localshuffle"
    assert h["provisional"] is True
    assert h["secondary"]["sov"]["verdict"] in ("supported", "inconclusive")


@R
def test_h1b_without_a_dose_in_the_window_is_unverified(tmp_path):
    # Only the p = 1 dose, far above +2 SESOI: sensitivity is not shown, so a supported H1b is a level result only.
    _un(tmp_path, np.random.default_rng(6), {"identity": 0.0, "xov": 0.0, "localshuffle": 0.36},
        sizes=((5, 3), (50, 3), (500, 3)))
    h = _run_r(tmp_path)["H1b"]
    assert h["positive_control"]["pass"] is False and h["informative"] is False
    assert h["verdict"] in ("supported (level result of unverified sensitivity)", "inconclusive")
    assert h["secondary"]["sov"]["verdict"] == "not run"


@R
def test_h1b_refutation_is_holm_corrected_across_sizes(tmp_path):
    # Verb-final cost 0.3 log2 at 500 MB only: refuted there after Holm; 0 elsewhere. The slope describes it.
    _un(tmp_path, np.random.default_rng(7), {"identity": 0.0, "xov": {500: 0.3}, "sov": 0.0},
        sizes=((5, 3), (50, 3), (500, 3)))
    h = _run_r(tmp_path)["H1b"]
    by = {r["size_mb"]: r for r in h["per_size"]}
    assert all(r["p_holm"] >= r["p"] - 1e-12 for r in h["per_size"])
    assert by[500]["refutes"] is True and by[5]["refutes"] is False
    assert by[500]["ci_holm_level"] == pytest.approx(1 - 0.05 / 3)  # smallest p of three: Bonferroni level
    assert h["verdict"] == "refuted" and "refutation_pattern" in h
    assert h["positive_control"]["ran"] is False and h["informative"] is None


@R
def test_singular_family_fit_is_refit_without_family(tmp_path):
    _bible(tmp_path, np.random.default_rng(12), sd_fam=0.0, center_within_family=True)
    p = _run_r(tmp_path)["H1"]["primary"]
    orig = p["singular_original_fit"]
    assert orig["singular"] is True and "(1|family)" in p["singular_rule"]
    assert p["verdict"] in ("supported", "refuted", "inconclusive") and "est" in orig


def _h3(d: Path, rng, b_bp=0.6, n_boot=100):
    lt, kinds = _language_table()
    fams = lt["family"].unique()
    u_fam = dict(zip(fams, rng.normal(0, 0.03, len(fams))))
    lt = lt.assign(y=8 + b_bp * lt["log_bp"] + 0.2 * (lt["script_type"] == "abugida") + lt["family"].map(u_fam)
                   + rng.normal(0, 0.03, len(lt)))
    lt.to_csv(d / "l.csv", index=False)
    blocks = {"writing": ["log_bp", "script_type", "space_separated"], "syntax": ["word_order"],
              "morphology": ["morphology", "case"], "pragmatics": ["pro_drop"]}
    cols = [c for b in blocks.values() for c in b]
    (d / "spec.json").write_text(json.dumps(_spec({"languages_bpe": "l.csv"}, kinds={c: kinds[c] for c in cols},
                                                  blocks=blocks, n_boot=n_boot)))


@R
def test_h3_intersection_union_test(tmp_path):
    _h3(tmp_path, np.random.default_rng(13))
    h3 = _run_r(tmp_path)["H3"]
    p = h3["primary"]
    assert set(p["D"]) == {"syntax", "morphology", "pragmatics"} == set(p["lower95_one_sided"]) == set(p["p_holm"])
    # writing carries the planted signal: every D_g and its one-sided lower bound are positive -> supported
    assert all(v > 0 for v in p["lower95_one_sided"].values()) and p["verdict"] == "supported"
    assert all(p["upper_holm"][g] >= p["D"][g] - 1e-9 or p["upper_holm"][g] > p["lower95_one_sided"][g] for g in p["D"])
    assert p["bootstrap"].startswith("language-level") and p["n_boot"] == 100
    fs = p["family_bootstrap_sensitivity"]
    assert fs["bootstrap"].startswith("two-stage family") and set(fs["lower95_one_sided"]) == set(p["D"])
    assert h3["verdict"] == p["verdict"]


@R
def test_h3_refuted_when_writing_explains_nothing(tmp_path):
    lt, kinds = _language_table()
    rng = np.random.default_rng(14)
    lt = lt.assign(y=8 + 0.8 * (lt["morphology"] == "agglutinative") + 0.1 * (lt["word_order"] == "SOV")
                   + rng.normal(0, 0.03, len(lt)))
    lt.to_csv(tmp_path / "l.csv", index=False)
    blocks = {"writing": ["log_bp"], "syntax": ["word_order"], "morphology": ["morphology"], "pragmatics": ["pro_drop"]}
    (tmp_path / "spec.json").write_text(json.dumps(_spec({"languages_bpe": "l.csv"},
                                                         kinds={c: kinds[c] for b in blocks.values() for c in b},
                                                         blocks=blocks, n_boot=200)))
    p = _run_r(tmp_path)["H3"]["primary"]
    # morphology carries the signal: D_morphology is clearly negative and survives Holm across the three blocks
    assert p["D"]["morphology"] < 0 and p["upper_holm"]["morphology"] < 0
    assert p["verdict"] == "refuted" and p["p_holm"]["morphology"] < 0.05


@R
def test_h2b_tokenizer_dependent_and_flexive_secondary(tmp_path):
    rng = np.random.default_rng(15)
    n_verse = 40
    v_y = rng.normal(0, 0.3, n_verse)
    rows = []
    # BPE: fusionalize costs nothing (supported); bytes: a 0.3 log2 cost (refuted) -> tokenizer-dependent
    for tok, eff in (("bpe", 0.0), ("byte", 0.3)):
        for var in ("identity", "fusionalize", "flexive"):
            for s in range(5):
                shift = eff if var != "identity" else 0.0
                rows.append(pd.DataFrame(dict(tokenizer=tok, base="tur", variant=var, seed=s, verse=np.arange(n_verse),
                                              y=8 + shift + v_y + rng.normal(0, 0.01) + rng.normal(0, 0.05, n_verse),
                                              auc=3 + rng.normal(0, 0.05) + rng.normal(0, 0.1, n_verse))))
    pd.concat(rows).to_csv(tmp_path / "cf.csv", index=False)
    (tmp_path / "spec.json").write_text(json.dumps(_spec(
        {"cf_verses": "cf.csv"}, h2b=dict(base="tur", variant="fusionalize", secondary=["flexive"]),
        transforms={"tur/fusionalize": "H2b (separate registered claim)", "tur/flexive": "H2b secondary (registered)"})))
    out = _run_r(tmp_path)
    h = out["H2b"]
    assert h["verdict"] == "supported" and h["secondary"]["tokenizer_B"]["verdict"] == "refuted"
    assert h["tokenizer_dependent"] is True and "tokenizer-dependent" in h["description"]
    fx = h["secondary_variants"]["flexive"]
    assert fx["tokenizer_A"]["verdict"] == "supported" and fx["tokenizer_dependent"] is True
    assert out["H4"]["n_confirmatory"] == 0  # H2b variants never enter the H4 Holm family


def test_failed_run_is_replaced_by_the_next_seed():
    rows = [dict(arm="bible", lang=l, tokenizer="bpe", seed=s, failed=False, mean_log2_bits=1.0)
            for l in ("a", "b", "c", "d", "e") for s in range(3)]
    rows[4]["failed"] = True  # b seed 1
    rows.append(dict(arm="bible", lang="b", tokenizer="bpe", seed=3, failed=False, mean_log2_bits=1.0))
    rows[7]["failed"] = True  # c seed 1: its rerun (seed 3) also failed
    rows.append(dict(arm="bible", lang="c", tokenizer="bpe", seed=3, failed=True, mean_log2_bits=1.0))
    rows.append(dict(arm="bible", lang="a", tokenizer="bpe", seed=4, failed=False, mean_log2_bits=1.0))  # stray extra
    r = registered_runs(pd.DataFrame(rows))
    by = {l: g.sort_values("slot") for l, g in r.groupby("lang")}
    assert by["a"]["seed"].tolist() == [0, 1, 2]  # extra seeds beyond the registered three are not used
    assert by["b"]["seed"].tolist() == [0, 2, 3] and by["b"]["rerun"].tolist() == [False, False, True]
    assert by["c"]["seed"].tolist() == [0, 1, 2] and by["c"]["failed"].sum() == 1  # kept and flagged
    assert all(g["slot"].tolist() == [0, 1, 2] for g in by.values())


def test_g3_share_is_a_variance_component_ratio():
    """Language means from single translations carry translation variance; G3 must not count it as language."""
    rng = np.random.default_rng(0)
    sd_lang, sd_tr, sd_seed = 0.10, 0.05, 0.01  # true share = 0.05^2 / (0.05^2 + 0.10^2) = 0.20
    langs = [f"l{i}" for i in range(400)]
    lang_eff = dict(zip(langs, rng.normal(0, sd_lang, len(langs))))
    rows = []
    for lang in langs:
        main = lang_eff[lang] + rng.normal(0, sd_tr)
        rows += [dict(arm="bible", lang=lang, tokenizer="bpe", seed=s, mean_log2_bits=main + rng.normal(0, sd_seed))
                 for s in range(3)]
    for lang in langs[:200]:
        for t in ("t2", "t3"):
            x = lang_eff[lang] + rng.normal(0, sd_tr)
            rows += [dict(arm="bible-xt", lang=f"{lang}__{t}", tokenizer="bpe", seed=s,
                          mean_log2_bits=x + rng.normal(0, sd_seed)) for s in range(3)]
    g = gates.g3(pd.DataFrame(rows), pd.DataFrame({"lang": langs}))
    assert g["value"] == pytest.approx(0.20, abs=0.04)
    assert g["share_naive"] < g["value"]  # the raw ratio double-counts translation variance as language variance
