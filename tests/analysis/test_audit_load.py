"""Audit regressions for the loader: failed-run rule baseline, dev-best without dev bits, eval-split guard."""

import json

import numpy as np
import pytest



def _run(root, arm="bible", lang="eng", tok="bpe", seed=0, totals=(800.0, 100.0, 90.0, 300.0), dev=None, split=None):
    d = root / arm / lang / tok / f"seed{seed}"
    d.mkdir(parents=True)
    n = len(totals) - 1
    meta = {"total_steps": n}
    if split:
        meta["eval_split"] = split
    (d / "meta.json").write_text(json.dumps(meta))
    with open(d / "curve.jsonl", "w") as f:
        for i, t in enumerate(totals):
            rec = {"step": i, "test_bits_total": t}
            if dev is not None:
                rec["dev_bits_total"] = dev[i]
            f.write(json.dumps(rec) + "\n")
    (d / "verse_bits.tsv").write_text("verse_id\tbits\ttokens\tbytes\nA\t%f\t3\t9\nB\t%f\t3\t9\n" % (totals[-1] / 2, totals[-1] / 2))
    return d


def test_failed_run_compares_with_first_trained_checkpoint(tmp_path):
    from scdg.analysis.load import load_results

    _run(tmp_path)  # 800 untrained -> 100 at the first checkpoint -> 300 final: failed under prereg section 8
    res = load_results(tmp_path)
    assert bool(res.runs["failed"].iloc[0])


def test_devbest_is_nan_without_dev_bits(tmp_path):
    from scdg.analysis.load import read_run

    d = _run(tmp_path, dev=[None, None, None, None])
    assert read_run(d, tmp_path).dev_bits is None
    d2 = _run(tmp_path, seed=1, dev=[50.0, 40.0, 30.0, 35.0])
    assert np.allclose(read_run(d2, tmp_path).dev_bits, [50, 40, 30, 35])


def test_dev_scored_run_is_refused_outside_a_dev_arm(tmp_path):
    from scdg.analysis.load import SchemaError, read_run

    d = _run(tmp_path, split="dev")
    with pytest.raises(SchemaError, match="eval_split"):
        read_run(d, tmp_path)
    ok = _run(tmp_path, arm="bible-ngram-dev", split="dev")
    read_run(ok, tmp_path)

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


def _set_final_verse_bits(d, a, b):
    (d / "verse_bits.tsv").write_text(f"verse_id\tbits\ttokens\tbytes\nA\t{a}\t3\t9\nB\t{b}\t3\t9\n")


@pytest.mark.parametrize("how", ["total_nan", "total_inf", "verse_nan", "curve_verse_inf", "loss_nan"])
def test_nonfinite_results_mark_the_run_failed(tmp_path, how):
    """NaN > x is False: a run with non-finite bits or loss must still count as failed (prereg section 8)."""
    from scdg.analysis.load import load_results

    d = _run(tmp_path, totals=(800.0, 100.0, 90.0, 80.0))
    recs = [json.loads(l) for l in (d / "curve.jsonl").read_text().splitlines()]
    if how == "total_nan":
        recs[-1]["test_bits_total"] = float("nan")
    elif how == "total_inf":
        recs[-1]["test_bits_total"] = float("inf")
    elif how == "verse_nan":
        _set_final_verse_bits(d, "nan", 40.0)
    elif how == "curve_verse_inf":
        for r in recs:
            r["verse_bits"] = [r["test_bits_total"] / 2] * 2
        recs[-1]["verse_bits"] = [float("inf"), 40.0]
    elif how == "loss_nan":
        for r in recs[1:]:
            r["train_loss"] = 2.0
        recs[2]["train_loss"] = float("nan")
    (d / "curve.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    with pytest.warns(UserWarning):
        res = load_results(tmp_path)
    assert bool(res.runs["failed"].iloc[0])


def test_finite_improving_run_is_not_failed(tmp_path):
    from scdg.analysis.load import load_results

    _run(tmp_path, totals=(800.0, 100.0, 90.0, 80.0))
    assert not bool(load_results(tmp_path).runs["failed"].iloc[0])


def test_only_one_rerun_per_failed_seed():
    """Seed 3 reruns failed seed 1; when seed 3 fails too, seed 4 is a second rerun and must not be used."""
    import pandas as pd

    from scdg.analysis.load import registered_runs

    rows = [dict(arm="bible", lang=l, tokenizer="bpe", seed=s, failed=False, mean_log2_bits=1.0)
            for l in ("a", "b") for s in range(3)]
    rows[4]["failed"] = True  # b seed 1
    rows += [dict(arm="bible", lang="b", tokenizer="bpe", seed=3, failed=True, mean_log2_bits=1.0),
             dict(arm="bible", lang="b", tokenizer="bpe", seed=4, failed=False, mean_log2_bits=1.0)]
    r = registered_runs(pd.DataFrame(rows))
    b = r[r["lang"] == "b"].sort_values("slot")
    assert 4 not in b["seed"].tolist()
    assert len(b) == 3 and b["failed"].sum() == 1  # the language is reported failed, not rescued by seed 4
    assert not b["rerun"].any()


def test_untagged_test_override_run_is_refused(tmp_path):
    from scdg.analysis.load import SchemaError, load_results

    d = _run(tmp_path, totals=(800.0, 100.0, 90.0, 80.0))
    meta = json.loads((d / "meta.json").read_text())
    (d / "meta.json").write_text(json.dumps(dict(meta, eval_split="test", untagged_test_override=True)))
    with pytest.raises(SchemaError, match="untagged_test_override"):
        load_results(tmp_path)


def test_run_commit_must_descend_from_the_prereg_tag(tmp_path):
    import subprocess

    from scdg.analysis.load import SchemaError, load_results

    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True,  # noqa: E731
                                    text=True).stdout.strip()
    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    shas = []
    for i in range(3):
        (repo / "f.txt").write_text(str(i))
        git("add", "f.txt")
        git("commit", "-qm", f"c{i}")
        shas.append(git("rev-parse", "HEAD"))

    def tree(name, sha):
        root = tmp_path / name
        d = _run(root, totals=(800.0, 100.0, 90.0, 80.0))
        meta = json.loads((d / "meta.json").read_text())
        (d / "meta.json").write_text(json.dumps(dict(meta, eval_split="test", **({"git_sha": sha} if sha else {}))))
        return root

    pre, post, fake, nosha = tree("pre", shas[0]), tree("post", shas[2]), tree("fake", "dryrun"), tree("nosha", None)
    load_results(pre, repo=repo)  # no tag yet: nothing to check against
    git("tag", "prereg-v1", shas[1])
    with pytest.raises(SchemaError, match="before the prereg-v1 tag"):
        load_results(pre, repo=repo)
    with pytest.raises(SchemaError, match="not found"):
        load_results(tree("unknown", "f" * 40), repo=repo)
    for ok in (post, fake, nosha):  # post-tag, dry-run marker and fake trees without a commit still load
        assert len(load_results(ok, repo=repo).runs) == 1


def test_flexive_is_secondary_only_when_its_build_is_lossless():
    import pandas as pd

    from scdg.analysis.export import flexive_is_lossless, transform_class

    runs = lambda *v: pd.DataFrame(dict(base="tur", variant="flexive", flexive_lossless=list(v)))
    assert flexive_is_lossless(runs(True, True))
    assert not flexive_is_lossless(runs(True, False))
    assert not flexive_is_lossless(runs(None, None))  # not recorded: not shown to be lossless
    assert transform_class("tur", "flexive", True) == "H2b secondary (registered)"
    assert transform_class("tur", "flexive", False).startswith("exploratory (lossy")


def test_registered_seed_count_is_not_the_mode_of_partial_results():
    """While most Bible languages have one finished seed, languages with all three keep all three."""
    import pandas as pd

    from scdg.analysis.load import registered_runs

    rows = [dict(arm="bible", lang=l, tokenizer="bpe", seed=0, failed=False, mean_log2_bits=1.0) for l in "abcde"]
    rows += [dict(arm="bible", lang="a", tokenizer="bpe", seed=s, failed=False, mean_log2_bits=1.0) for s in (1, 2)]
    r = registered_runs(pd.DataFrame(rows))
    assert sorted(r.loc[r["lang"] == "a", "seed"]) == [0, 1, 2]
