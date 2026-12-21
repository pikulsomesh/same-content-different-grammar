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


def _bible(d: Path, rng, beta_sov=0.0, b_bp=0.5, abugida=0.15, sd_lang=0.04, sd_fam=0.03, n_verse=30, seeds=3):
    """Verse-level log2 bits with SOV entangled with script (as in the real sample) and a planted SOV effect."""
    lt, kinds = _language_table()
    fams = lt["family"].unique()
    u_fam = dict(zip(fams, rng.normal(0, sd_fam, len(fams))))
    mu = (8 + beta_sov * (lt["word_order3"] == "SOV") + b_bp * lt["log_bp"] + abugida * (lt["script_type"] == "abugida")
          + lt["family"].map(u_fam) + rng.normal(0, sd_lang, len(lt))).to_numpy()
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
                                                  blocks=blocks)))


@R
@pytest.mark.parametrize("beta", [0.0, 0.15])
def test_h1_recovers_word_order_effect_despite_script_confound(tmp_path, beta):
    _bible(tmp_path, np.random.default_rng(11), beta_sov=beta)
    h1 = _run_r(tmp_path)["H1"]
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


@R
def test_h1b_positive_control_with_one_seed_borrows_run_variance(tmp_path):
    rng = np.random.default_rng(5)
    docs = np.arange(30)
    d_doc = rng.normal(0, 0.3, len(docs))
    rows = []
    for size, n_seeds in ((5, 3), (50, 3), (500, 1)):
        for var, eff in (("identity", 0.0), ("sov", 0.0), ("localshuffle", 0.36)):
            for s in range(n_seeds):
                rows.append(pd.DataFrame(dict(size_mb=size, variant=var, seed=s, document=docs,
                                              y=9 - 0.3 * np.log2(size) + eff + d_doc + rng.normal(0, 0.04)
                                              + rng.normal(0, 0.02, len(docs)))))
    pd.concat(rows).to_csv(tmp_path / "un.csv", index=False)
    (tmp_path / "spec.json").write_text(json.dumps(_spec({"un_cf": "un.csv"})))
    h = _run_r(tmp_path)["H1b"]
    pc = h["positive_control"]
    assert pc["provisional"] is True and pc["n_seeds"] == 1 and "joint model" in pc["note"]
    assert pc["ci95"][0] < 0.36 < pc["ci95"][1]
    # Run SD 0.04 -> the contrast's SE is about 0.04 * sqrt(2) = 0.057 (estimated from few runs), far above the
    # document-level 0.02 * sqrt(2/30) = 0.005 that a one-seed model without run variance reports
    assert pc["se"] > 0.02
    assert h["provisional"] is True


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
