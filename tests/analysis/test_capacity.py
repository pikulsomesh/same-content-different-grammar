"""Capacity arm (un-<size>mb-<params>m): reported beside the 10M arm at the same size, never pooled into H1b."""

import pandas as pd

from scdg.analysis.counterfactual import capacity_effects


def _row(arm, variant, seed, y, params=10e6):
    return dict(arm=arm, lang=f"eng-cf-{variant}", tokenizer="bpe", seed=seed, base="eng", variant=variant,
                mean_log2_bits=y, n_params=params)


def test_capacity_effects_beside_10m():
    rows = [_row("un-50mb", "identity", s, 7.00 + 0.001 * s) for s in range(3)]
    rows += [_row("un-50mb", "xov", s, 7.05 + 0.001 * s) for s in range(3)]
    rows += [_row("un-50mb-40m", "identity", 0, 6.80, 40e6), _row("un-50mb-40m", "xov", 0, 6.82, 40e6)]
    rows += [_row("un-5mb", "xov", 0, 9.0)]  # other sizes are not the capacity arm's comparison
    cap = capacity_effects(pd.DataFrame(rows))
    assert len(cap) == 1
    r = cap.iloc[0]
    assert (r["arm"], r["size_arm"], r["params_label"], r["variant"], r["n_seeds"]) == ("un-50mb-40m", "un-50mb", "40M", "xov", 1)
    assert abs(r["d"] - 0.02) < 1e-9 and pd.isna(r["lo"])
    assert abs(r["d_10m"] - 0.05) < 1e-9 and r["n_seeds_10m"] == 3
    assert abs(r["d_minus_10m"] + 0.03) < 1e-9


def test_no_capacity_runs():
    cap = capacity_effects(pd.DataFrame([_row("un-50mb", "identity", 0, 7.0)]))
    assert cap.empty and "d_minus_10m" in cap.columns
