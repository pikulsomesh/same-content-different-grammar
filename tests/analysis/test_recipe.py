"""prereg §3: one training recipe per arm; registered scale epochs; Bible runs never truncate."""

import json

import pytest

from scdg.config import apply_tokenizer_context, load_config


def _run(root, arm="bible", lang="eng", tok="bpe", seed=0, config=None, **meta_extra):
    d = root / arm / lang / tok / f"seed{seed}"
    d.mkdir(parents=True)
    meta = {"total_steps": 2, **meta_extra}
    if config is not None:
        meta["config"] = config
    (d / "meta.json").write_text(json.dumps(meta))
    with open(d / "curve.jsonl", "w") as f:
        for i, t in enumerate((800.0, 120.0, 100.0)):
            f.write(json.dumps({"step": i, "test_bits_total": t}) + "\n")
    (d / "verse_bits.tsv").write_text("verse_id\tbits\ttokens\nA\t50\t3\nB\t50\t3\n")
    return d


def _cfg(path="configs/bible.yaml", tok="bpe", **train):
    cfg = apply_tokenizer_context(load_config(path, {"tokenizer": {"kind": tok}, "train": train}))
    return cfg.to_dict()


def test_same_recipe_loads_and_wall_clock_settings_are_ignored(tmp_path):
    from scdg.analysis.load import load_results

    _run(tmp_path, lang="eng", config=_cfg())
    _run(tmp_path, lang="tur", config=_cfg(checkpoint_minutes=5.0, eval_batch_size=16))
    _run(tmp_path, lang="eng", tok="byte", config=_cfg(tok="byte"))  # other tokenizer: own context
    res = load_results(tmp_path, repo=None)
    assert len(res.runs) == 3
    assert "recipe" not in res.runs.columns or res.runs["recipe"].str.startswith("{").all()


def test_saturated_bpe_vocabulary_is_not_another_recipe(tmp_path):
    # train.py sets model.vocab_size to the trained tokenizer's size; a small corpus can stop below the target
    from scdg.analysis.load import load_results

    _run(tmp_path, lang="eng", config=_cfg())
    small = _cfg()
    small["model"]["vocab_size"] = 3419
    _run(tmp_path, lang="tpi", config=small)
    assert len(load_results(tmp_path, repo=None).runs) == 2


def test_mixed_recipes_in_one_arm_are_refused(tmp_path):
    from scdg.analysis.load import SchemaError, load_results

    _run(tmp_path, lang="eng", config=_cfg())
    _run(tmp_path, lang="tur", config=_cfg(lr=1e-3))
    with pytest.raises(SchemaError, match=r"train\.lr"):
        load_results(tmp_path, repo=None)


def test_achieved_vocab_may_differ_but_requested_may_not(tmp_path):
    from scdg.analysis.load import SchemaError, load_results

    small = _cfg()
    small["model"]["vocab_size"] = 3419  # BPE ran out of merges (Tok Pisin)
    _run(tmp_path, lang="eng", config=_cfg())
    _run(tmp_path, lang="tpi", config=small)
    assert len(load_results(tmp_path, repo=None).runs) == 2

    asked = _cfg()
    asked["tokenizer"]["vocab_size"] = 2048
    _run(tmp_path, lang="tur", config=asked)
    with pytest.raises(SchemaError, match=r"tokenizer\.vocab_size"):
        load_results(tmp_path, repo=None)


def test_dev_pilot_arms_may_vary(tmp_path):
    from scdg.analysis.load import load_results

    _run(tmp_path, arm="bible-dev", lang="eng", config=_cfg(), eval_split="dev")
    _run(tmp_path, arm="bible-dev", lang="tur", config=_cfg(lr=1e-3), eval_split="dev")
    assert len(load_results(tmp_path, repo=None).runs) == 2


def test_runs_without_recorded_config_are_not_compared(tmp_path):
    from scdg.analysis.load import load_results

    _run(tmp_path, lang="eng", config=_cfg())
    _run(tmp_path, lang="tur")
    _run(tmp_path, lang="cmn", config={"dryrun": True})
    assert len(load_results(tmp_path, repo=None).runs) == 3


def test_bible_run_with_truncated_verses_is_refused(tmp_path):
    from scdg.analysis.load import SchemaError, read_run

    d = _run(tmp_path, config=_cfg(), truncated_train=3)
    with pytest.raises(SchemaError, match="truncated"):
        read_run(d, tmp_path, repo=None)


def test_scale_run_may_truncate_but_must_use_registered_epochs(tmp_path):
    from scdg.analysis.load import SchemaError, read_run

    ok = _run(tmp_path, arm="un-50mb", config=_cfg("configs/scale.yaml"), truncated_train=7)
    read_run(ok, tmp_path, repo=None)
    bad = _run(tmp_path, arm="un-500mb", config=_cfg("configs/scale.yaml"))  # 10 epochs; registered 2
    with pytest.raises(SchemaError, match="2 epochs"):
        read_run(bad, tmp_path, repo=None)
    good = _run(tmp_path, arm="un-500mb", lang="fra", config=_cfg("configs/scale-500mb.yaml"))
    read_run(good, tmp_path, repo=None)


def test_scale_configs_match_registered_epochs():
    from scdg.analysis.recipe import SCALE_EPOCHS

    assert load_config("configs/scale.yaml").train.epochs == SCALE_EPOCHS["un-50mb"] == SCALE_EPOCHS["os-smax"]
    big = load_config("configs/scale-500mb.yaml")
    assert big.train.epochs == SCALE_EPOCHS["un-500mb"]
    # everything else is the scale recipe
    small = load_config("configs/scale.yaml")
    big.train.epochs = small.train.epochs
    assert big.to_dict() == small.to_dict()


def test_one_language_must_use_one_data_build(tmp_path):
    from scdg.analysis.load import SchemaError, load_results

    a = {"train": "a" * 64, "test": "b" * 64}
    _run(tmp_path, lang="eng-cf-sov", seed=0, data_sha256=a)
    _run(tmp_path, lang="eng-cf-sov", tok="byte", seed=0, data_sha256=a)
    _run(tmp_path, lang="eng-cf-identity", seed=0, data_sha256={"train": "c" * 64, "test": "b" * 64})
    _run(tmp_path, lang="eng-cf-sov", seed=2)  # no hash recorded: not compared
    assert len(load_results(tmp_path, repo=None).runs) == 4
    _run(tmp_path, lang="eng-cf-sov", seed=1, data_sha256={"train": "d" * 64, "test": "b" * 64})
    with pytest.raises(SchemaError, match="different data builds"):
        load_results(tmp_path, repo=None)
