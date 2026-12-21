import json

import pandas as pd
import pytest

from scdg.analysis import counterfactual, export, pipeline, rstats


def test_counterfactual_effects_use_identity_control(loaded):
    res, _ = loaded
    eff = counterfactual.effects(res.runs).set_index("variant")
    assert (eff["control"] == "identity").all()
    assert "identity" not in eff.index
    # sov: same endpoint as identity, slower learning (fake truth)
    assert -0.07 < eff.loc["sov", "d_mean_log2_bits_lo"] and eff.loc["sov", "d_mean_log2_bits_hi"] < 0.07
    assert eff.loc["sov", "d_auc_norm_lo"] > 0
    assert eff.loc["sov", "cls"] == "confirmatory" and eff.loc["ipa", "cls"] == "exploratory (lossy)"
    assert eff.loc["gender_add", "cls"] == "confirmatory"
    assert eff.loc["gender_remove", "cls"] == "exploratory (lossy)"  # Hindi: removing agreement loses information
    assert eff.loc["sov_case", "cls"].startswith("exploratory")


def test_export_writes_model_tables(loaded, tmp_path):
    res, langs = loaded
    spec = export.export(res, langs, tmp_path, n_boot=10)
    assert spec["sesoi"] == pytest.approx(0.070)
    assert spec["blocks"]["writing"] == ["log_bp", "script_type"]
    assert "translation_style" in spec["controls"]
    assert spec["transforms"]["eng/sov"] == "confirmatory"
    assert spec["transforms"]["eng/prodrop"].startswith("exploratory")
    assert spec["excluded_from_confirmatory"] == ["epo"]
    # H4 signed prediction 3 uses the confirmatory case transform (DEVIATIONS 2026-12-21, H4)
    assert spec["h4_signed"]["case"] == "case_pron" and spec["h4_signed"]["sov_case"] == "sov_case_pron"
    assert spec["h4_signed"]["harmonic"] == "consistent_head_final"
    assert {"eng/case_pron", "eng/sov_case_pron"} <= set(spec["transforms"])
    assert set(spec["quality_risk_langs"]) == {"kor", "zul"}  # the high-risk ones in the small sample
    for f in spec["files"].values():
        assert (tmp_path / f).exists()
    import pandas as pd

    v = pd.read_csv(tmp_path / spec["files"]["verses_bpe"])
    assert set(v["word_order3"]) <= {"SOV", "SVO", "other"}
    assert "epo" not in set(v["lang"])
    assert len(v) == 26 * 3 * 60  # 27 languages in the small sample, Esperanto left out


def test_pipeline_without_r(fake_tree, tmp_path):
    root, langs, _ = fake_tree
    s = pipeline.run(root, langs, tmp_path, n_boot=50, confirmatory=False)
    assert s["fake"] is True
    assert s["gates"]["decision"]["outcome"] == "all_pass"
    for name in ("fig1_learning_curves", "fig2_rankings", "fig3_tokenizer_agreement", "fig4a_scale_un",
                 "fig4b_scale_opensubtitles", "fig5_counterfactual"):
        assert (tmp_path / "figures" / f"{name}.png").exists()
        assert (tmp_path / "figures" / f"{name}.pdf").exists()
    report = (tmp_path / "report.md").read_text()
    assert "Simulated results" in report and "Not run" in report
    assert json.loads((tmp_path / "summary.json").read_text())["n_runs"] == s["n_runs"]


@pytest.mark.skipif(not rstats.r_available(), reason="Rscript with lme4/lmerTest not installed")
def test_registered_r_models_recover_fake_truth(fake_tree, tmp_path):
    root, langs, truth = fake_tree
    langs_df = pd.read_csv(langs)
    s = pipeline.run(root, langs, tmp_path, n_boot=30, make_figures=False)
    c = s["confirmatory"]
    assert c["status"] == "ok", c
    # H1 primary is adjusted for writing system: word order truly has no effect in the fake
    adj = c["H1"]["primary"]
    assert adj["ci95"][0] < 0 < adj["ci95"][1]
    assert "unadjusted" in c["H1"]["secondary"]
    # registered low-power rule: realized writing-adjusted residual SD reported with H1 and H2
    lp = c["low_power_rule"]
    assert 0 < lp["H1"]["value"] <= lp["H1"]["residual_sd_language_means"] and lp["H2"]["value"] > 0
    assert c["H1"]["low_powered"] == c["H2"]["low_powered"] == (lp["realized_sd"] > 0.07)
    # H2: the agglutinative gap is real in the fake (0.05 nats = 0.072 log2 bits) under both tokenizers
    gap = c["H2"]["secondary"]["tokenizer_A"]
    assert gap["ci95"][0] < 0.05 / 0.6931 < gap["ci95"][1]
    assert c["H2"]["secondary"]["interaction"]["gap_shrinks"] is False
    assert c["H2"]["robustness"]["without_low_confidence_morphology"]["n_obs"] < c["H2"]["primary"]["n_obs"]
    # H3: writing (byte premium) dominates in the fake
    assert c["H3"]["primary"]["D"] > 0
    assert "without_bible_byte_premium" in c["H3"]["robustness"]
    assert c["H1"]["robustness"]["without_pre1950_editions"]["n_obs"] < c["H1"]["primary"]["n_obs"]
    assert "exploratory_without_goldfish_bible" in c["H2"]["robustness"]
    # Baseline-relative refit: the fake n-gram shares each language's effects, so the difference has no
    # word-order effect beyond run noise
    br = c["baseline_relative"]["y_ngram_char"]
    assert abs(br["H1"]["est"]) < 0.02 and br["H1"]["verdict"] == "supported" and "D" in br["H3"]
    assert c["dev_best_checkpoint"]["H1"]["verdict"] in ("supported", "inconclusive") and "D" in c["dev_best_checkpoint"]["H3"]
    g = s["gates"]
    assert g["residualized"]["G1a"]["value"] is not None and g["residualized"]["G2"]["value"] is not None
    assert g["baseline_agreement"]["bpe vs bible-ngram-char"]["rho"] > 0.9
    # H4: sov converges and is slower; nogender converges without a speed change
    t = {(x["base"], x["variant"]): x for x in c["H4"]["transforms"]}
    assert t[("eng", "sov")]["converges"] and t[("eng", "sov")]["speed_effect"]
    assert t[("hin", "romanize")]["converges"] and not t[("hin", "romanize")]["speed_effect"]
    assert t[("hin", "gender_remove")]["class"] == "exploratory (lossy)"
    assert t[("eng", "prodrop")]["class"].startswith("exploratory")
    assert c["H4"]["verdict"] == "supported"
    sg = c["H4"]["signed"]
    assert sg["sov_slower_than_identity"]["verdict"] == "supported"
    assert sg["harmonic_no_slower_than_sov"]["verdict"] == "supported"
    assert sg["case_reduces_sov_cost"]["est"] < 0
    assert all(t["speed_threshold"] > 0 for t in c["H4"]["transforms"])
    # H2b: fusionalized Turkish converges (0.01 nats apart in the fake) under both tokenizers
    assert c["H2b"]["verdict"] == "supported"
    assert c["H2b"]["secondary"]["tokenizer_B"]["verdict"] == "supported"
    # H1b positive control: the local shuffle has a clear cost at 500 MB
    assert c["H1b"]["positive_control"]["pass"] is True and c["H1b"]["informative"] is True
    assert len(c["H1b"]["consistent_head_final"]) == 3
    # H1b: SOV relinearization has no final cost at any UN size in the fake
    assert [r["size_mb"] for r in c["H1b"]["per_size"]] == [5, 50, 500]
    assert c["H1b"]["verdict"] in ("supported", "inconclusive")
    assert all(abs(r["est"]) < 0.07 for r in c["H1b"]["per_size"])
    cs = {x["name"]: x for x in c["coding_sensitivity"]}
    assert set(cs["family: alternative coding (hat)"]["verdicts"]) == {"H1", "H2", "H3"}
    assert set(cs["morphology: alternative coding (ben, pes)"]["verdicts"]) == {"H1", "H2", "H3"}
    assert c["H2"]["secondary"]["flexivity"]["n_langs"] == len(langs_df) - 3  # deu, spa uncoded; epo excluded
    assert "Coding sensitivity" in (tmp_path / "report.md").read_text()


@pytest.mark.skipif(not rstats.r_available(), reason="Rscript with lme4/lmerTest not installed")
def test_h1b_provisional_with_one_seed_at_500mb(tmp_path):
    from scdg.analysis import fake

    fake.generate(tmp_path / "results", n_items=40, seeds=3, n_checkpoints=5, seeds_500mb=1, seed=2,
                  langs=["eng", "hin", "fra", "spa", "rus", "arb", "cmn", "tur", "jpn", "fin", "swh", "tam"])
    s = pipeline.run(tmp_path / "results", tmp_path / "languages.csv", tmp_path / "out", n_boot=10, make_figures=False)
    h = s["confirmatory"]["H1b"]
    assert h["provisional"] is True
    by = {r["size_mb"]: r for r in h["per_size"]}
    assert by[500]["provisional"] is True and by[5]["provisional"] is False
    assert abs(by[500]["est"]) < 0.07
    assert s["gates"]["checks"][2]["provisional"] is True


def test_language_table_from_repository():
    from pathlib import Path

    from scdg.analysis import languages

    repo = Path(__file__).resolve().parents[2]
    if not (repo / "typology/data/features_coded.csv").exists():
        pytest.skip("typology tables not in this checkout")
    t = languages.build(repo)
    assert len(t) == 50 and t["lang"].is_unique
    assert set(t["word_order"]) <= {"SOV", "SVO", "VSO", "VOS", "verb-initial", "no-dominant", "not coded"}
    assert t.set_index("lang").loc["epo", "family"] == "Artificial Language"
    assert t["high_risk"].sum() == 7
    assert t["morph_low_confidence"].sum() == 8
    assert "not coded" not in set(t["morphology"]) | set(t["gender"]) | set(t["case"])
    assert t["byte_premium"].notna().all()
    assert {"meaning", "formal", "literal"} >= set(t["translation_style"])


def test_export_errors_on_missing_registered_predictor(loaded, tmp_path):
    res, langs = loaded
    bad = langs.copy()
    bad.loc[bad["lang"] == "tur", "byte_premium"] = float("nan")
    with pytest.raises(ValueError, match=r"log_bp \(from byte_premium\): tur"):
        export.export(res, bad, tmp_path, n_boot=10)
    bad = langs.copy()
    bad.loc[bad["lang"].isin(["hin", "fin"]), "translation_style"] = None
    with pytest.raises(ValueError, match="translation_style: .*fin"):
        export.export(res, bad, tmp_path, n_boot=10)


def test_export_warns_about_languages_missing_from_the_table(loaded, tmp_path):
    res, langs = loaded
    with pytest.warns(UserWarning, match="no row in the language table.*: hin, tur"):
        spec = export.export(res, langs[~langs["lang"].isin(["tur", "hin"])], tmp_path, n_boot=10)
    v = pd.read_csv(tmp_path / spec["files"]["verses_bpe"])
    assert not {"tur", "hin"} & set(v["lang"])


def test_report_labels_h1_h2_low_powered():
    from scdg.analysis import report

    t = dict(est=0.01, pct_change=0.7, ci90=[-0.1, 0.12], ci95=[-0.12, 0.14], df=30.0, p_tost=0.2,
             verdict="inconclusive", model_used="default optimizer")
    conf = dict(status="ok", r_version="R", lme4="1", lmerTest="3", sesoi=0.07,
                H1=dict(primary=t, verdict="inconclusive", low_powered=True, residual_sd=0.09),
                H2=dict(primary=t, verdict="inconclusive", low_powered=True, residual_sd=0.06),
                low_power_rule=dict(threshold=0.07, realized_sd=0.09, low_powered=True,
                                    H1=dict(value=0.09), H2=dict(value=0.06)))
    text = "\n".join(report.hypotheses_section(conf))
    assert "| H1 | inconclusive (low-powered) |" in text and "| H2 | inconclusive (low-powered) |" in text
    assert "residual SD" in text and "0.090" in text and "0.060" in text and "**low-powered**" in text
    conf["low_power_rule"]["low_powered"] = False
    conf["H1"]["low_powered"] = conf["H2"]["low_powered"] = False
    text = "\n".join(report.hypotheses_section(conf))
    assert "(low-powered)" not in text and "not low-powered" in text
