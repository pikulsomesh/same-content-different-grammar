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
