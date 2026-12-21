"""Exploratory cost normalizations (per verse, character, whitespace word, UTF-8 byte)."""

import json

import numpy as np
import pandas as pd
import pytest

from scdg.analysis import export, normalization, pipeline, rstats


def test_text_units_counts_code_points_words_and_bytes():
    u = normalization.text_units(["In the beginning", "дух божий", "日本語"])
    assert u["chars"].tolist() == [16, 9, 3]
    assert u["words"].tolist() == [3, 2, 1]
    assert u["bytes"].tolist() == [16, 17, 9]
    assert normalization.text_units(["日本語"], space_separated=False)["words"].isna().all()


def _items(langs, n=4):
    return pd.DataFrame([dict(arm="bible", tokenizer="bpe", lang=l, seed=0, variant=None, item=f"GAL 1:{i + 1}")
                         for l in langs for i in range(n)])


def test_unit_sources_in_order_of_preference(tmp_path):
    repo = tmp_path
    (repo / "data/bible").mkdir(parents=True)
    pd.DataFrame(dict(lang=["eng", "tha"], chars_per_verse=[130.0, 110.0], words_per_verse=[25.0, 3.0],
                      bytes_per_verse=[135.0, 320.0], space_segmented=[1, 0])) \
        .to_csv(repo / "data/bible/covariates.csv", index=False)
    d = repo / "data/processed/bible/deu"
    d.mkdir(parents=True)
    (d / "test.txt").write_text("Im Anfang war\ndas Wort\nund das\nWort ä\n", encoding="utf-8")
    (d / "test_ids.txt").write_text("GAL 1:1\nGAL 1:2\nGAL 1:3\nGAL 1:4\n")
    langs = pd.DataFrame(dict(lang=["eng", "deu", "tha", "xxx"], space_separated=[1, 1, 0, 1]))
    u = normalization.unit_counts(_items(["eng", "deu", "tha", "xxx"]), langs, repo=repo)
    src = u.groupby("lang")["units_source"].first()
    assert src["deu"] == "test text" and src["eng"].startswith("covariates") and src["xxx"] == "missing"
    deu = u[u["lang"] == "deu"].set_index("item")
    assert deu.loc["GAL 1:1", ["chars", "words", "bytes"]].tolist() == [13, 3, 13]
    assert deu.loc["GAL 1:4", "bytes"] == 7  # ä is two bytes
    assert u.loc[u["lang"] == "eng", "chars"].eq(130).all()
    assert u.loc[u["lang"] == "tha", "words"].isna().all()  # no spaces between words: no word count

    # units.csv (the fake generator's) wins over everything else
    given = tmp_path / "units.csv"
    pd.DataFrame(dict(lang="deu", item=[f"GAL 1:{i + 1}" for i in range(4)], chars=1, words=1, bytes=1)).to_csv(given, index=False)
    u2 = normalization.unit_counts(_items(["deu"]), langs, repo=repo, units_csv=given)
    assert (u2["units_source"] == "units.csv").all() and (u2["chars"] == 1).all()


def test_per_character_ranking_recovers_planted_rates():
    # bits = chars x rate: per character the order follows the rate, per verse it follows chars x rate.
    rng = np.random.default_rng(0)
    langs = [f"l{i}" for i in range(8)]
    rate = dict(zip(langs, np.linspace(1.0, 3.0, 8)))
    length = dict(zip(langs, rng.permutation(np.linspace(50, 400, 8))))
    rows = []
    for l in langs:
        for s in range(3):
            for v in range(20):
                c = length[l] * (1 + 0.1 * np.sin(v))
                b = c * rate[l] * np.exp(rng.normal(0, 0.01))
                rows.append(dict(arm="bible", tokenizer="bpe", lang=l, seed=s, item=str(v), bits=b,
                                 log2_bits=np.log2(b), chars=c, words=c / 5, bytes=c))
    it = pd.DataFrame(rows)
    nit = normalization.normalized_items(it.drop(columns=["chars", "words", "bytes"]), it[["lang", "item", "chars", "words", "bytes"]].drop_duplicates())
    vals = normalization.run_values(nit)
    # per_verse is exactly the registered statistic (mean log2 bits per verse)
    ref = it.groupby(["lang", "seed"])["log2_bits"].mean().reset_index()
    m = vals.merge(ref, on=["lang", "seed"])
    assert np.allclose(m["per_verse"], m["log2_bits"])
    r = normalization.rankings(vals, n_boot=20)
    pc = r[r["normalization"] == "per_char"].set_index("lang")["rank"]
    assert pc.sort_values().index.tolist() == langs
    pooled = vals.groupby("lang")["pooled_per_char"].mean()
    assert np.allclose(pooled, pd.Series(rate), rtol=0.02)
    agr = normalization.agreement(vals, n_boot=50)
    row = agr[(agr["normalization"] == "per_char") & (agr["against"] == "per_verse")].iloc[0]
    assert row["n_langs"] == 8 and -1 <= row["spearman_rho"] <= 1 and row["rho_lo"] <= row["rho_hi"]
    # bytes == chars here, so per byte and per character agree perfectly
    pb = agr[(agr["normalization"] == "per_char") & (agr["against"] == "per_byte")].iloc[0]
    assert pb["spearman_rho"] == pytest.approx(1.0)


def test_pipeline_writes_normalization_tables_and_section(fake_tree, tmp_path):
    root, langs, _ = fake_tree
    s = pipeline.run(root, langs, tmp_path, n_boot=20, make_figures=False, confirmatory=False)
    n = s["normalization"]
    assert n["status"] == "ok" and n["label"].startswith("exploratory")
    assert n["units_source"] == {"units.csv": sorted(set(pd.read_csv(langs)["lang"]) - {"epo"})}
    assert {"cmn", "jpn", "tha", "mya"} <= set(n["no_word_count"])
    for f in ("normalization_values.csv", "normalization_rankings.csv", "normalization_agreement.csv"):
        assert (tmp_path / "tables" / f).exists()
    agr = pd.read_csv(tmp_path / "tables" / "normalization_agreement.csv")
    ref = agr[agr["against"] == "per_verse"]
    assert set(ref["normalization"]) == {"per_char", "per_word", "per_byte"}
    assert set(ref["tokenizer"]) == {"bpe", "byte"}
    assert "epo" not in set(pd.read_csv(tmp_path / "tables" / "normalization_values.csv")["lang"])
    report = (tmp_path / "report.md").read_text()
    assert "Other cost normalizations — exploratory (not registered)" in report
    assert json.loads((tmp_path / "summary.json").read_text())["normalization"]["status"] == "ok"


@pytest.mark.skipif(not rstats.r_available(), reason="Rscript with lme4/lmerTest not installed")
def test_model_refits_use_registered_code(fake_tree, loaded, tmp_path):
    root, _, _ = fake_tree
    res, langs = loaded
    res = res.registered()
    spec = export.export(res, langs, tmp_path / "model_data", n_boot=10)
    s = normalization.run(res, langs, tmp_path, spec, n_boot=20, model_boot=10, units_csv=root.parent / "units.csv")
    m = s["models"]
    assert m["status"] == "ok", m
    fits = m["fits"]
    assert set(fits) == {"per_verse", "per_char", "per_word", "per_byte"}
    for norm in fits:
        assert fits[norm]["H1"]["verdict"] in {"supported", "refuted", "inconclusive"}
        assert fits[norm]["H2"]["term"] == "morphologyagglutinative"
        assert "D" in fits[norm]["H3"] and "lower95_one_sided" in fits[norm]["H3"]
    # Fake bytes are English bytes x byte premium: the verse intercept and the log byte premium covariate absorb
    # them (up to byte rounding), so per byte reproduces the per-verse H1 estimate.
    assert fits["per_byte"]["H1"]["est"] == pytest.approx(fits["per_verse"]["H1"]["est"], abs=0.005)
    assert fits["per_word"]["H1"]["n_langs"] < fits["per_verse"]["H1"]["n_langs"]
    assert "Primary H1–H3 models refit" in normalization.report_section(s)
