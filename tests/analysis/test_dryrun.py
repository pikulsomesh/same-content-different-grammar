"""End-to-end dry run (scdg.analysis.dryrun): fake outputs for the real run list, in the real writers' formats."""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from scdg.analysis import dryrun, pipeline
from scdg.analysis.load import find_runs, read_run

ROOT = Path(__file__).resolve().parents[2]
SMALL = {"bible": 40, "un": 30, "os": 30}


def _manifest(tmp: Path) -> Path:
    m = tmp / "expected.yaml"
    m.write_text(
        "groups:\n"
        "  - {name: Bible, arm: bible, langs: 'eng, tur, hin, cmn, arb, uig, rus, jpn', tokenizers: [bpe, byte], seeds: [0, 1, 2]}\n"
        "  - {name: Extras, arm: bible, langs: '@data/bible/extras.csv:lang', tokenizers: [bpe, byte], seeds: [0, 1, 2]}\n"
        "  - {name: Llama, arm: bible-llama, langs: 'eng, tur, hin, cmn, rus', tokenizers: [bpe], seeds: [0]}\n"
        "  - {name: Ngram, arm: bible-ngram-char, langs: 'eng, tur, hin, cmn, arb, uig, rus, jpn', tokenizers: [byte], seeds: [0]}\n"
        "  - {name: UN, arm: [un-5mb, un-500mb], langs: 'arb, cmn, eng, fra, rus, spa', tokenizers: [bpe], seeds: [0, 1, 2]}\n"
        "  - {name: UN cf, arm: [un-5mb, un-500mb], langs: 'eng-cf-identity, eng-cf-sov', tokenizers: [bpe], seeds: [0]}\n"
    )
    return m


def test_every_expected_run_is_written_and_reads_back(tmp_path):
    keys = dryrun.generate(tmp_path / "results", ROOT, items=SMALL)
    sys.path.insert(0, str(ROOT / "scripts"))
    import progress

    expected = {k for g in progress.load_groups(ROOT / "configs/expected_runs.yaml", ROOT) for k in g.keys}
    assert set(keys) == expected
    found = find_runs(tmp_path / "results")
    assert len(found) == len(expected)
    for p in found[:: max(1, len(found) // 60)]:
        r = read_run(p, tmp_path / "results")
        assert r.item_curve is not None and len(r.item_ids) > 0


def test_refuses_results_dir(tmp_path):
    with pytest.raises(SystemExit):
        dryrun.generate(ROOT / "results" / "x", ROOT)


def test_trainer_schedule_and_fields(tmp_path):
    # the trainer evaluates at step 0, every round(5%) steps and at the end: 21 trained checkpoints when 5% does
    # not divide the run
    assert dryrun.eval_steps(1860) == [0, *range(93, 1861, 93)]
    assert len(dryrun.eval_steps(103125)) == 22
    d = tmp_path / "r"
    dryrun.write_neural_run(d, "bible", "eng", "bpe", 0, True, SMALL)
    rec = json.loads((d / "curve.jsonl").read_text().splitlines()[0])
    assert {"step", "epoch", "verses_seen", "train_loss", "test_bits_total", "test_bits_per_verse", "test_bits_per_byte",
            "dev_bits_total", "dev_bits_per_verse", "elapsed_s", "verse_bits"} == set(rec)
    assert rec["step"] == 0 and rec["train_loss"] is None
    tsv = (d / "verse_bits.tsv").read_text().splitlines()
    assert tsv[0] == "verse_id\tbits\ttokens\tbytes" and tsv[1].startswith("GAL 1:1\t")


def test_ngram_writer_matches_scdg_ngram(tmp_path):
    # same files and fields as the real n-gram scorer
    from scdg.ngram import run as ngram_run

    data = tmp_path / "data"
    data.mkdir()
    (data / "train.txt").write_text("in the beginning was the word\nand the word was with god\n" * 20)
    (data / "test.txt").write_text("the word was god\nin the beginning\n")
    (data / "test_ids.txt").write_text("GAL 1:1\nGAL 1:2\n")
    ngram_run(data, tmp_path / "real", 5, "test", "eng", "char")
    dryrun.write_ngram_run(tmp_path / "fake", "bible-ngram-char", "eng", SMALL)
    for f in ("meta.json",):
        assert set(json.loads((tmp_path / "real" / f).read_text())) == set(json.loads((tmp_path / "fake" / f).read_text()))
    real = [json.loads(l) for l in (tmp_path / "real" / "curve.jsonl").read_text().splitlines()]
    fake = [json.loads(l) for l in (tmp_path / "fake" / "curve.jsonl").read_text().splitlines()]
    assert [set(r) for r in real] == [set(r) for r in fake] and [r["step"] for r in fake] == [0, 1]
    assert (tmp_path / "real" / "verse_bits.tsv").read_text().splitlines()[0] == \
        (tmp_path / "fake" / "verse_bits.tsv").read_text().splitlines()[0]


@pytest.fixture(scope="module")
def dry_build(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("dry")
    dryrun.generate(tmp / "results", ROOT, manifest=str(_manifest(tmp)), items=SMALL)
    out = tmp / "analysis"
    s = pipeline.run(tmp / "results", "auto", out, n_boot=20, make_figures=True, confirmatory=False, repo=ROOT)
    return s, out


def test_script_controls_stay_out_of_the_sample(dry_build):
    s, out = dry_build
    ranks = pd.read_csv(out / "tables" / "rankings.csv")
    assert not ranks["lang"].str.endswith("-latn").any()
    g1a = next(c for c in s["gates"]["checks"] if c["gate"] == "G1a")
    assert g1a["value"] is not None
    sc = {(r["lang"], r["tokenizer"]): r for r in s["gates"]["script_controls"]}
    assert set(sc) == {(l, t) for l in ("uig-latn", "arb-latn") for t in ("bpe", "byte")}
    assert sc[("uig-latn", "bpe")]["twin"] == "uig"
    assert s["n_langs"]["bible"] == 8 and s["script_controls"] == ["arb-latn", "uig-latn"]
    assert "Same-text script controls" in (out / "report.md").read_text()


def test_counterfactual_variants_are_not_ranked_as_languages(dry_build):
    s, out = dry_build
    ranks = pd.read_csv(out / "tables" / "rankings.csv")
    assert not ranks["lang"].str.contains("-cf-").any()
    assert set(ranks.loc[ranks["arm"] == "un-5mb", "lang"]) == {"arb", "cmn", "eng", "fra", "rus", "spa"}
    assert s["n_langs"]["un-5mb"] == 6 and s["n_variants"]["un-5mb"] == 2
    assert "un-5mb (6 languages, 2 counterfactual variants)" in (out / "report.md").read_text()


def test_llama_robustness_is_reported(dry_build):
    s, out = dry_build
    aa = s["gates"]["architecture_agreement"]
    assert aa["bible-llama vs bible (bpe)"]["n_langs"] == 5
    assert "Llama-style robustness" in (out / "report.md").read_text()


def test_single_flagged_family_is_not_split_into_letters():
    # jsonlite auto_unbox writes a one-family vector as a bare string ("Koreanic"); the report listed "K, o, r, ..."
    from scdg.analysis.report import _robust

    line = _robust({"bootstrap_lofo": dict(level="language means", estimate=0.1, boot_ci95=[0, 0.2], n_boot=10,
                                           boot_failed=0, lofo_range=[0, 0.2], lofo_flagged="Koreanic")})[0]
    assert line.endswith("across a bound or zero: Koreanic.")
    assert (ROOT / "src/scdg/analysis/confirmatory.R").read_text().count("lofo_flagged = I(flagged)") == 1


def test_extra_translations_are_labelled(dry_build):
    s, _ = dry_build
    assert s["n_variants"]["un-5mb"] == 2 and s["n_translations"]["un-5mb"] == 0


def test_per_verse_learning_speed_varies_within_a_run(tmp_path):
    # with a constant per-verse normalized area, H4's verse-level speed model is degenerate (singular, SE ~ 1e-8)
    import numpy as np
    from scdg.analysis.load import normalized_auc

    d = tmp_path / "results" / "bible-cf" / "eng-cf-sov" / "bpe" / "seed0"
    dryrun.write_neural_run(d, "bible-cf", "eng-cf-sov", "bpe", 0, True, SMALL)
    r = read_run(d, tmp_path / "results")
    assert np.std(normalized_auc(r.frac, r.item_curve)) > 1e-3


def test_partial_real_tree_leaves_the_gate_incomplete(dry_build):
    # 8 of the 50 registered languages: G1a must not be decided, so the gate outcome cannot be 'all_pass'
    s, _ = dry_build
    g1a = next(c for c in s["gates"]["checks"] if c["gate"] == "G1a")
    assert g1a["status"].startswith("incomplete") and g1a["passed"] is None and g1a["n_langs_expected"] == 50
    assert s["gates"]["decision"]["outcome"] in ("incomplete", "G1a_or_G3_fails")
    assert s["gates"]["decision"]["outcome"] != "all_pass"
