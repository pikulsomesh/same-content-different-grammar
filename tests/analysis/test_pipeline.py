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
    assert spec["blocks"]["writing"] == ["log_bp", "script_type", "space_separated"]
    assert spec["writing_sensitivity"]["continuous_block"] == ["log_bp", "log2_grapheme_inventory", "space_separated"]
    assert "log2_grapheme_inventory" in spec["writing_sensitivity"]["plus_grapheme_inventory"]
    assert "translation_style" in spec["controls"]
    assert spec["transforms"]["eng/sov"] == "confirmatory"
    assert spec["transforms"]["eng/prodrop"].startswith("exploratory")
    assert spec["excluded_from_confirmatory"] == ["epo"]
    assert set(spec["quality_risk_langs"]) == {"kor", "zul"}  # the high-risk ones in the small sample
    for f in spec["files"].values():
        assert (tmp_path / f).exists()
    import pandas as pd

    v = pd.read_csv(tmp_path / spec["files"]["verses_bpe"])
    assert set(v["word_order3"]) <= {"SOV", "SVO", "other"}
    assert "epo" not in set(v["lang"])
    assert len(v) == 26 * 3 * 60  # 27 languages in the small sample, Esperanto left out


@pytest.mark.parametrize("base, variant, cls", [
    ("eng", "sov", "confirmatory"), ("eng", "vso", "confirmatory"), ("eng", "head_final", "confirmatory"),
    ("hin", "head_initial", "confirmatory"), ("eng", "gender_add", "confirmatory"), ("eng", "case_pron", "confirmatory"),
    ("hin", "romanize", "confirmatory"),
    # 70% parser-agreement rule (DEVIATIONS 2026-12-21): Hindi SVO/VSO, English SOV + case_pron, consistent head-final
    ("hin", "svo", "exploratory (parser agreement below 70%)"), ("hin", "vso", "exploratory (parser agreement below 70%)"),
    ("eng", "sov_case_pron", "2x2 cell for H4 signed prediction 3 (not a Holm member)"),
    ("eng", "consistent_head_final", "exploratory (parser agreement below 70%)"),
    # the head-direction flip is one transform (adpositions + relative clauses); its components are exploratory
    ("eng", "postpositions", "exploratory (one component of the head-direction flip)"),
    ("eng", "relcl_pre", "exploratory (one component of the head-direction flip)"),
    ("hin", "prepositions", "exploratory (one component of the head-direction flip)"),
    ("hin", "relcl_post", "exploratory (one component of the head-direction flip)"),
    # base-specific: a transform registered for one base is not confirmatory on the other
    ("eng", "svo", "exploratory (not a registered single-feature transform)"),
    ("hin", "sov", "exploratory (not a registered single-feature transform)"),
    ("eng", "case", "exploratory (not a registered single-feature transform)"),
    ("eng", "xov", "exploratory (not a registered single-feature transform)"),
    ("eng", "prodrop", "exploratory (lossy)"), ("hin", "ipa", "exploratory (lossy)"),
    ("hin", "gender_remove", "exploratory (lossy)"),
    ("tur", "fusionalize", "H2b (separate registered claim)"), ("tur", "flexive", "H2b secondary (registered)"),
])
def test_transform_classes_follow_the_registered_list(base, variant, cls):
    assert export.transform_class(base, variant) == cls


def test_every_confirmatory_transform_is_a_built_variant():
    from scdg.counterfactual.registry import VARIANTS

    built = {(v.lang, v.name) for v in VARIANTS.values()}
    assert export.CONFIRMATORY_TRANSFORMS <= built
    assert export.PARSER_DEMOTED <= built and set(export.H2B_SECONDARY) <= built
    assert not export.CONFIRMATORY_TRANSFORMS & export.PARSER_DEMOTED


def test_export_h1b_variants_doses_and_spec(loaded, tmp_path):
    res, langs = loaded
    spec = export.export(res, langs, tmp_path, n_boot=10)
    un = pd.read_csv(tmp_path / spec["files"]["un_cf"])
    got = {sz: set(g["variant"]) for sz, g in un.groupby("size_mb")}
    assert {"identity", "xov", "sov", "consistent_head_final", "localshuffle", "localshuffle_p25", "localshuffle_p10",
            "parsenoise"} <= got[5] == got[50]
    assert "parsenoise" not in got[500] and "localshuffle_p10" not in got[500] and "xov" in got[500]
    h = spec["h1b"]
    assert h["primary"] == "xov" and h["secondary"] == ["sov"]
    assert h["doses"] == {"localshuffle_p10": 0.10, "localshuffle_p25": 0.25, "localshuffle": 1.0}
    assert h["dose_at_largest"] == "localshuffle_p25" and h["parse_noise"] == "parsenoise"
    assert spec["h2b"] == dict(base="tur", variant="fusionalize", secondary=["flexive"])
    assert spec["transforms"]["tur/flexive"] == "H2b secondary (registered)"
    assert spec["transforms"]["hin/svo"] == "exploratory (parser agreement below 70%)"
    conf = {k for k, v in spec["transforms"].items() if v == "confirmatory"}
    assert "hin/svo" not in conf and "eng/postpositions" not in conf and "eng/sov" in conf
    assert set(spec["h4_signed_exploratory"]) == {"harmonic_no_slower_than_sov"}


def test_export_h1b_with_secondary_only(loaded, tmp_path):
    """S-O-V-X alone still exports the UN table (the registered fallback variant)."""
    res, langs = loaded
    items = res.items
    res.items = items[~((items["variant"] == "xov") & items["arm"].str.startswith("un-"))]
    try:
        spec = export.export(res, langs, tmp_path, n_boot=10)
    finally:
        res.items = items
    un = pd.read_csv(tmp_path / spec["files"]["un_cf"])
    assert "xov" not in set(un["variant"]) and "sov" in set(un["variant"])


def test_report_shows_registered_h1b_h2b_h3_fields():
    from scdg.analysis import report

    t = dict(est=0.01, pct_change=0.7, ci90=[-0.03, 0.05], ci95=[-0.04, 0.06], df=8.0, p=0.6, p_tost=0.01,
             verdict="supported", model_used="default optimizer", size_mb=5, p_holm=1.0, ci_holm=[-0.05, 0.07])
    dose = dict(t, variant="localshuffle_p25", p_dose=0.25, est=0.1, ci95=[0.05, 0.15], in_window=True, excludes_0=True,
                n_seeds=3)
    conf = dict(
        status="ok", r_version="R", lme4="1", lmerTest="3", sesoi=0.07,
        H1b=dict(claim="verb-final", primary_variant="xov", per_size=[t], verdict="supported (level result of "
                 "unverified sensitivity)", realized_run_sd=0.02, slope_per_doubling=dict(est=0.001, ci95=[-0.01, 0.01]),
                 secondary=dict(sov=dict(per_size=[t], verdict="supported")),
                 positive_control=dict(ran=True, rule="dose rule", per_size=[
                     dict(size_mb=5, basis="measured", doses=[dose], shown=True),
                     dict(size_mb=500, basis="inferred from the smaller sizes", doses=[], shown=False)]),
                 parse_noise=dict(variant="parsenoise", per_size=[t])),
        H2b=dict(claim="fusion", primary=dict(t, n_seeds=5), verdict="supported", tokenizer_dependent=True,
                 secondary=dict(tokenizer_B=dict(t, verdict="refuted")),
                 secondary_variants=dict(flexive=dict(variant="flexive", tokenizer_A=t, tokenizer_B=t, verdict="supported",
                                                      tokenizer_dependent=False))),
        H3=dict(claim="writing", blocks=dict(writing=["log_bp"], syntax=["word_order"]), verdict="supported",
                primary=dict(delta_adj_r2=dict(writing=0.5, syntax=0.1), D=dict(syntax=0.4),
                             lower95_one_sided=dict(syntax=0.2), p_holm=dict(syntax=0.001), upper_holm=dict(syntax=0.6),
                             n_boot=100, boot_failed=0, n_langs=49, verdict="supported",
                             family_bootstrap_sensitivity=dict(lower95_one_sided=dict(syntax=0.1), n_boot=50,
                                                               boot_failed=1, verdict="supported"))))
    text = "\n".join(report.hypotheses_section(conf))
    assert "| H2b | supported (tokenizer-dependent) |" in text
    assert "Primary, xov, 5 MB" in text and "Secondary, sov, 5 MB" in text and "Holm across sizes" in text
    assert "localshuffle_p25" in text and "500 MB no (inferred from the smaller sizes)" in text
    assert "Parse-noise control" in text and "Realized run-level SD" in text
    assert "Secondary variant flexive" in text and "**tokenizer-dependent**" in text
    assert "Intersection–union test" in text and "| syntax | 0.400 | 0.200 |" in text
    assert "two-stage family bootstrap" in text


def test_pipeline_without_r(fake_tree, tmp_path):
    root, langs, _ = fake_tree
    s = pipeline.run(root, langs, tmp_path, n_boot=50, confirmatory=False)
    assert s["fake"] is True
    assert s["gates"]["decision"]["outcome"] == "all_pass"
    for name in ("fig1_learning_curves", "fig2_rankings", "fig3_tokenizer_agreement", "fig4a_scale_un",
                 "fig4b_scale_opensubtitles", "fig5_counterfactual", "fig0_h1b_scale", "fig6_ngram_baseline",
                 "fig7_verse_difficulty"):
        assert (tmp_path / "figures" / f"{name}.png").exists()
        assert (tmp_path / "figures" / f"{name}.pdf").exists()
    report = (tmp_path / "report.md").read_text()
    assert "Simulated results" in report and "Not run" in report
    assert "Which verses are hard everywhere?" in report and s["verse_difficulty"]["status"] == "ok"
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
    # H2: the agglutinative gap is real in the fake (0.05 nats = 0.072 log2 bits) under both tokenizers
    gap = c["H2"]["secondary"]["tokenizer_A"]
    assert gap["ci95"][0] < 0.05 / 0.6931 < gap["ci95"][1]
    assert c["H2"]["secondary"]["interaction"]["gap_shrinks"] is False
    assert c["H2"]["robustness"]["without_low_confidence_morphology"]["n_obs"] < c["H2"]["primary"]["n_obs"]
    # H3: writing (byte premium) dominates in the fake; intersection-union test over every grammatical block
    h3p = c["H3"]["primary"]
    assert set(h3p["D"]) == set(h3p["lower95_one_sided"]) == set(h3p["p_holm"]) == set(c["H3"]["blocks"]) - {"writing"}
    assert all(v > 0 for v in h3p["D"].values())
    assert h3p["verdict"] == ("supported" if all(v > 0 for v in h3p["lower95_one_sided"].values()) else h3p["verdict"])
    assert h3p["bootstrap"].startswith("language-level") and "family_bootstrap_sensitivity" in h3p
    assert "without_bible_byte_premium" in c["H3"]["robustness"]
    # H1/H2 robustness: wild cluster bootstrap (Rademacher, family level), not the percentile family bootstrap
    wb = c["H1"]["robustness"]["bootstrap_lofo"]["wild_cluster"]
    assert wb["method"].startswith("wild cluster bootstrap") and 0 <= wb["p_wild"] <= 1 and wb["ci95"][0] < wb["ci95"][1]
    # Singular-fit rule: a reported singular original always comes with the refit that gives the verdict
    for t in (c["H1"]["primary"], c["H2"]["primary"]):
        if "singular_original_fit" in t:
            assert t["singular_original_fit"]["singular"] is True and "refit" in t["singular_rule"]
    assert c["H1"]["robustness"]["without_pre1950_editions"]["n_obs"] < c["H1"]["primary"]["n_obs"]
    assert "exploratory_without_goldfish_bible" in c["H2"]["robustness"]
    # Baseline-relative refit: the fake n-gram shares each language's effects, so the difference has no
    # word-order effect beyond run noise
    br = c["baseline_relative"]["y_ngram_char"]
    assert abs(br["H1"]["est"]) < 0.02 and br["H1"]["verdict"] == "supported" and "lower95_one_sided" in br["H3"]
    assert c["dev_best_checkpoint"]["H1"]["verdict"] in ("supported", "inconclusive") and "D" in c["dev_best_checkpoint"]["H3"]
    nat = c["exploratory_naturalness"]
    assert nat["with_exposure_interaction"]["H1"]["verdict"] != "not estimable"
    assert nat["without_exposed"]["n_langs"] < nat["with_exposure_interaction"]["n_langs"]
    g = s["gates"]
    assert g["residualized"]["G1a"]["value"] is not None and g["residualized"]["G2"]["value"] is not None
    assert g["baseline_agreement"]["bpe vs bible-ngram-char"]["rho"] > 0.9
    # H4: sov converges and is slower; nogender converges without a speed change
    t = {(x["base"], x["variant"]): x for x in c["H4"]["transforms"]}
    assert t[("eng", "sov")]["converges"] and t[("eng", "sov")]["speed_effect"]
    assert t[("hin", "romanize")]["converges"] and not t[("hin", "romanize")]["speed_effect"]
    assert t[("hin", "gender_remove")]["class"] == "exploratory (lossy)"
    assert t[("eng", "prodrop")]["class"].startswith("exploratory")
    # Hindi SVO fails the 70% parser-agreement rule: exploratory, out of the Holm family
    assert t[("hin", "svo")]["class"] == "exploratory (parser agreement below 70%)"
    assert "p_holm" not in (t[("hin", "svo")].get("step2") or {})
    assert t[("tur", "flexive")]["class"] == "H2b secondary (registered)"
    assert c["H4"]["verdict"] == "supported"
    sg = c["H4"]["signed"]
    assert sg["sov_slower_than_identity"]["status"] == "confirmatory"
    assert sg["harmonic_no_slower_than_sov"]["status"].startswith("exploratory")
    assert sg["sov_slower_than_identity"]["verdict"] == "supported"
    assert sg["harmonic_no_slower_than_sov"]["verdict"] == "supported"
    assert sg["case_reduces_sov_cost"]["est"] < 0
    assert all(t["speed_threshold"] > 0 for t in c["H4"]["transforms"])
    # H2b: fusionalized Turkish converges (0.01 nats apart in the fake) under both tokenizers
    assert c["H2b"]["verdict"] == "supported"
    assert c["H2b"]["secondary"]["tokenizer_B"]["verdict"] == "supported"
    assert c["H2b"]["tokenizer_dependent"] is False
    fx = c["H2b"]["secondary_variants"]["flexive"]
    assert fx["tokenizer_A"]["verdict"] == "supported" and fx["tokenizer_B"] is not None
    # H1b positive control (graded dose): p = 0.25 lands in [+SESOI, +2 SESOI] at 5 and 50 MB; 500 MB is inferred
    pc = c["H1b"]["positive_control"]
    by = {x["size_mb"]: x for x in pc["per_size"]}
    assert by[5]["shown"] is True and by[50]["shown"] is True
    assert by[500]["basis"] == "inferred from the smaller sizes" and by[500]["shown"] is True
    p25 = [r for r in by[5]["doses"] if r["variant"] == "localshuffle_p25"][0]
    assert p25["in_window"] and p25["excludes_0"]
    full = [r for r in by[5]["doses"] if r["variant"] == "localshuffle"][0]
    assert full["est"] > 2 * 0.07 and not full["in_window"]  # p = 1 alone overshoots the window
    assert pc["pass"] is True and c["H1b"]["informative"] is True
    assert len(c["H1b"]["consistent_head_final"]) == 3
    assert [r["size_mb"] for r in c["H1b"]["parse_noise"]["per_size"]] == [5, 50]
    # H1b: verb-final (primary) and S-O-V-X (secondary) have no final cost at any UN size in the fake
    assert c["H1b"]["primary_variant"] == "xov"
    assert [r["size_mb"] for r in c["H1b"]["per_size"]] == [5, 50, 500]
    assert c["H1b"]["verdict"] in ("supported", "inconclusive")
    assert all(abs(r["est"]) < 0.07 and r["p_holm"] >= r["p"] and not r["refutes"] for r in c["H1b"]["per_size"])
    sov = c["H1b"]["secondary"]["sov"]
    assert [r["size_mb"] for r in sov["per_size"]] == [5, 50, 500] and sov["verdict"] in ("supported", "inconclusive")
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


def _small_fake(tmp_path):
    from scdg.analysis import fake

    root = tmp_path / "results"
    fake.generate(root, n_items=20, seeds=3, n_checkpoints=4, langs=["eng", "deu", "tur", "hin", "fin"],
                  scale=False, counterfactual=False, extra_translations=False, seed=3)
    return root, tmp_path / "languages.csv"


def test_unknown_primary_arm_language_is_not_dropped_silently(tmp_path):
    import shutil
    from pathlib import Path

    root, langs = _small_fake(tmp_path)
    shutil.copytree(root / "bible" / "eng", root / "bible" / "xyz")  # in neither the table nor extras.csv
    with pytest.raises(ValueError, match="xyz"):
        pipeline.run(root, langs, tmp_path / "out", n_boot=10, make_figures=False, confirmatory=False,
                     repo=Path(__file__).resolve().parents[2])


def test_registered_script_control_is_kept_apart(tmp_path):
    import shutil
    from pathlib import Path

    root, langs = _small_fake(tmp_path)
    shutil.copytree(root / "bible" / "tur", root / "bible" / "uig-latn")  # listed in data/bible/extras.csv
    s = pipeline.run(root, langs, tmp_path / "out", n_boot=10, make_figures=False, confirmatory=False,
                     repo=Path(__file__).resolve().parents[2])
    assert s["script_controls"] == ["uig-latn"] and s["n_langs"]["bible"] == 5
