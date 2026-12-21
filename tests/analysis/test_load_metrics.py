import json

import numpy as np
import pytest

from scdg.analysis import metrics
from scdg.analysis.load import load_results, normalized_auc
from scdg.analysis.schema import SchemaError


def test_tables_have_expected_shape(loaded):
    res, langs = loaded
    bible = res.runs[res.runs["arm"] == "bible"]
    assert len(bible) == len(langs) * 2 * 3  # languages x tokenizers x seeds
    assert set(res.arms) >= {"bible", "bible-cf", "bible-xt", "un-5mb", "un-500mb", "os-5mb", "os-smax"}
    assert bible["n_checkpoints"].eq(10).all()
    assert bible["has_item_curves"].all()
    assert not res.runs["failed"].any()
    assert res.items.groupby(["arm", "lang", "tokenizer", "seed"]).size().eq(60).all()
    assert np.allclose(res.items["log2_bits"], np.log2(res.items["bits"]))


def test_frac_comes_from_total_steps(loaded):
    res, _ = loaded
    c = res.curves[(res.curves["arm"] == "bible") & (res.curves["lang"] == "eng")]
    assert c["frac"].min() == 0.0 and c["frac"].max() == 1.0
    assert sorted(c["frac"].unique()) == pytest.approx([0.0] + [i / 10 for i in range(1, 11)])


def test_normalized_auc():
    frac = np.array([0.0, 0.5, 1.0])
    y = np.array([100.0, 4.0, 2.0])
    # checkpoint 0 is excluded: trapezoid over [0.5, 1] of (4, 2) = 1.5, divided by final 2
    assert normalized_auc(frac, y) == pytest.approx(0.75)
    flat = normalized_auc(np.linspace(0, 1, 21), np.full(21, 7.0))
    assert flat == pytest.approx(0.95)  # area over [0.05, 1] of a flat curve, divided by its value
    both = normalized_auc(frac, np.stack([y, 2 * y], axis=1))
    assert both == pytest.approx([0.75, 0.75])


def test_faster_learner_has_smaller_auc(loaded):
    res, _ = loaded
    r = res.runs[(res.runs["arm"] == "bible-cf") & (res.runs["tokenizer"] == "bpe")]
    m = r.groupby("lang")["auc_norm"].mean()
    assert m["eng-cf-sov"] > m["eng-cf-identity"]  # tau x 1.3 in the fake
    assert set(r["base"]) == {"eng", "hin", "tur"} and "identity" in set(r["variant"])


def test_jsonl_format_and_validation(tmp_path):
    root = tmp_path / "results"
    p = root / "bible" / "eng" / "bpe" / "seed0.jsonl"
    p.parent.mkdir(parents=True)
    recs = [dict(step=s, frac=s / 10, item_bits=[10.0 - s / 2, 20.0 - s], item_ids=["a", "b"]) for s in (0, 5, 10)]
    p.write_text("\n".join(json.dumps(r) for r in recs))
    res = load_results(root)
    assert res.runs.loc[0, "final_bits"] == pytest.approx(15.0)
    assert list(res.items["item"]) == ["a", "b"]

    recs[1]["frac"] = 1.5
    p.write_text("\n".join(json.dumps(r) for r in recs))
    with pytest.raises(SchemaError, match="frac"):
        load_results(root)
    recs[1].update(frac=0.5, item_ids=["a"])
    p.write_text("\n".join(json.dumps(r) for r in recs))
    with pytest.raises(SchemaError, match="item_ids"):
        load_results(root)


def test_unfinished_run_directory_is_a_failed_run(tmp_path, write_run):
    # e.g. stopped by a non-finite loss: scdg.train raises before the final evaluation, so no verse_bits.tsv
    d = tmp_path / "results" / "bible" / "eng" / "bpe" / "seed0"
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"total_steps": 100}))
    (d / "curve.jsonl").write_text(json.dumps({"step": 0, "test_bits_total": 5.0}) + "\n")
    (d / "verse_bits.tsv").write_text("verse_id\tbits\ttokens\tbytes\nv1\t5.0\t3\t9\n")
    write_run(tmp_path / "results", seed=1, finished=False)
    write_run(tmp_path / "results", seed=2, totals=(100.0, float("nan"), 30.0, 20.0))
    write_run(tmp_path / "results", lang="fra")
    with pytest.warns(UserWarning, match="incomplete"):
        res = load_results(tmp_path / "results")
    a = res.all_runs.set_index(["lang", "seed"])
    assert a.loc[("eng", 0), "fail_reason"].startswith("incomplete")
    assert a.loc[("eng", 1), "fail_reason"].startswith("incomplete")
    assert a.loc[("eng", 2), "fail_reason"].startswith("non-finite")
    assert a.loc["eng", "failed"].all() and "pending" in a.loc[("eng", 0), "status"]
    assert list(res.runs["lang"]) == ["fra"] and set(res.items["lang"]) == {"fra"}


def test_seed_ci():
    m, sd, lo, hi = metrics.seed_ci([1.0, 2.0, 3.0])
    assert m == 2.0 and sd == 1.0
    assert hi - m == pytest.approx(4.302653 / np.sqrt(3), rel=1e-5)  # t(0.975, 2)
    assert np.isnan(metrics.seed_ci([1.0])[3])


def test_rankings_order_and_intervals(loaded):
    res, _ = loaded
    rk = metrics.rankings(res.runs[res.runs["arm"] == "bible"], n_boot=200)
    g = rk[rk["tokenizer"] == "bpe"].set_index("lang")
    assert sorted(g["rank"]) == list(range(1, len(g) + 1))
    assert (g["rank_lo"] <= g["rank"]).all() and (g["rank"] <= g["rank_hi"]).all()
    means = res.runs[(res.runs["arm"] == "bible") & (res.runs["tokenizer"] == "bpe")].groupby("lang")["mean_log2_bits"].mean()
    assert g["rank"].idxmin() == means.idxmin()


def test_failed_run_rule_compares_with_first_trained_checkpoint(tmp_path, write_run):
    root = tmp_path / "results"
    # untrained 100 bits, first trained checkpoint 20, final 30: worse than the first checkpoint (prereg section 8)
    write_run(root, seed=0, totals=(100.0, 20.0, 25.0, 30.0), final=(12.0, 18.0))
    write_run(root, seed=1, totals=(100.0, 40.0, 30.0, 20.0), final=(8.0, 12.0))
    with pytest.warns(UserWarning):
        runs = load_results(root).all_runs.set_index("seed")
    assert bool(runs.loc[0, "failed"]) and not bool(runs.loc[1, "failed"])


@pytest.mark.parametrize("dev", [[None] * 4, [50.0, None, 40.0, 45.0], [50.0, float("nan"), 40.0, 45.0]])
def test_dev_best_needs_finite_dev_bits_at_every_checkpoint(tmp_path, dev, write_run):
    root = tmp_path / "results"
    write_run(root, dev=dev)
    res = load_results(root)
    assert res.items["log2_bits_devbest"].isna().all()
    assert "devbest_frac" not in res.runs or res.runs["devbest_frac"].isna().all()


def test_dev_best_picks_lowest_dev_checkpoint(tmp_path, write_run):
    root = tmp_path / "results"
    write_run(root, dev=[50.0, 45.0, 30.0, 35.0])
    res = load_results(root)
    assert res.runs.loc[0, "devbest_frac"] == pytest.approx(2 / 3)
    assert res.items["log2_bits_devbest"].notna().all()


@pytest.mark.parametrize("split, ok", [(None, True), ("test", True), ("dev", False)])
def test_confirmatory_load_rejects_runs_scored_on_another_split(tmp_path, split, ok, write_run):
    root = tmp_path / "results"
    write_run(root, meta_extra={} if split is None else {"eval_split": split})
    if ok:
        assert len(load_results(root).runs) == 1
    else:
        with pytest.raises(SchemaError, match="eval_split='dev'"):
            load_results(root)
        assert len(load_results(root, require_test_split=False).runs) == 1


def test_dev_split_runs_are_allowed_in_a_dev_arm(tmp_path, write_run):
    root = tmp_path / "results"
    write_run(root)
    write_run(root, arm="bible-ngram-dev", tok="byte", meta_extra={"eval_split": "dev"})
    assert set(load_results(root).runs["arm"]) == {"bible", "bible-ngram-dev"}
