import json

import pytest

from scdg.toy import write_toy_corpus
from scdg.train import main

from conftest import ROOT


@pytest.mark.parametrize("backend", ["mlx", "torch"])
def test_train_resume_and_outputs(tmp_path, backend):
    pytest.importorskip("mlx.core" if backend == "mlx" else "torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_sov"]
    out = tmp_path / "run"
    args = ["--data", str(d), "--tokenizer", "bpe", "--config", str(ROOT / "configs/smoke.yaml"),
            "--backend", backend, "--out", str(out), "--max-steps", "6"]
    main(args)
    curve = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
    assert curve[0]["step"] == 0 and curve[-1]["step"] == 6
    lines = (out / "verse_bits.tsv").read_text().splitlines()
    assert lines[0].startswith("verse_id") and len(lines) == 9
    meta = json.loads((out / "meta.json").read_text())
    assert meta["backend"] == backend and meta["test_verses"] == 8


def test_resume_from_checkpoint(tmp_path):
    pytest.importorskip("torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_svo"]
    out = tmp_path / "run"
    base = ["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
            "--backend", "torch", "--out", str(out)]
    main(base + ["--max-steps", "4", "--keep-checkpoint"])
    meta = json.loads((out / "_work" / "checkpoint" / "meta.json").read_text())
    assert meta["step"] == 4
    main(base + ["--max-steps", "4", "--resume"])  # already complete: no new training steps
    steps = [json.loads(l)["step"] for l in (out / "curve.jsonl").read_text().splitlines()]
    assert steps[-1] == 4


def test_resume_drops_curve_rows_logged_after_checkpoint(tmp_path):
    pytest.importorskip("torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_svo"]
    out = tmp_path / "run"
    base = ["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
            "--backend", "torch", "--out", str(out), "--max-steps", "8"]
    main(base[:-1] + ["4", "--keep-checkpoint"])  # checkpoint at step 4
    # simulate a crash after evaluations past the checkpoint were logged
    with open(out / "curve.jsonl", "a") as f:
        f.write(json.dumps({"step": 6}) + "\n")
    main(base)
    steps = [json.loads(l)["step"] for l in (out / "curve.jsonl").read_text().splitlines()]
    assert steps == sorted(set(steps)) and steps[-1] == 8


def test_eval_split_and_empty_verse_guard(tmp_path):
    pytest.importorskip("torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_svo"]
    (d / "dev.txt").write_text("\n".join((d / "train.txt").read_text().splitlines()[:5]) + "\n")
    out = tmp_path / "run"
    base = ["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
            "--backend", "torch", "--max-steps", "2"]
    main(base + ["--out", str(out), "--eval-split", "dev"])
    meta = json.loads((out / "meta.json").read_text())
    assert meta["eval_split"] == "dev" and meta["test_verses"] == 5
    torch = pytest.importorskip("torch")
    assert meta["device"] == ("mps" if torch.backends.mps.is_available() else "cpu")
    lines = (d / "test.txt").read_text().splitlines()
    lines[3] = " "
    (d / "test.txt").write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="empty test verses"):
        main(base + ["--out", str(tmp_path / "run2")])


def test_dev_bits_logged_every_checkpoint(tmp_path):
    pytest.importorskip("torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_sov"]
    base = ["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
            "--backend", "torch", "--max-steps", "4"]
    out = tmp_path / "nodev"
    main(base + ["--out", str(out)])
    curve = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
    assert all(r["dev_bits_total"] is None for r in curve)

    (d / "dev.txt").write_text("\n".join((d / "train.txt").read_text().splitlines()[:6]) + "\n")
    out = tmp_path / "withdev"
    main(base + ["--out", str(out)])
    curve = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
    assert len(curve) >= 2 and all(r["dev_bits_total"] > 0 for r in curve)
    assert json.loads((out / "meta.json").read_text())["dev_verses"] == 6
    assert len(curve[-1]["verse_bits"]) == 8  # per-verse bits stay test-only

    out = tmp_path / "evaldev"
    main(base + ["--out", str(out), "--eval-split", "dev"])
    r = json.loads((out / "curve.jsonl").read_text().splitlines()[-1])
    assert r["dev_bits_total"] == r["test_bits_total"]


def test_byte_context_and_truncation_guard(tmp_path):
    pytest.importorskip("torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_svo"]  # verses up to ~95 bytes
    base = ["--data", str(d), "--config", str(ROOT / "configs/smoke.yaml"), "--backend", "torch",
            "--max-steps", "2"]
    short = json.dumps({"model": {"block_size": 64}})
    with pytest.raises(ValueError, match="would be truncated"):
        main(base + ["--tokenizer", "byte", "--out", str(tmp_path / "a"), "--override", short])
    main(base + ["--tokenizer", "byte", "--out", str(tmp_path / "b"), "--override", short, "--allow-truncation"])
    meta = json.loads((tmp_path / "b" / "meta.json").read_text())
    assert meta["block_size"] == 64 and meta["truncated_train"] > 0 and meta["truncated_test"] > 0

    ctx = json.dumps({"model": {"block_size": 64, "byte_block_size": 128}})
    main(base + ["--tokenizer", "byte", "--out", str(tmp_path / "c"), "--override", ctx])
    meta = json.loads((tmp_path / "c" / "meta.json").read_text())
    assert meta["block_size"] == meta["config"]["model"]["block_size"] == 128
    assert meta["truncated_train"] == meta["truncated_test"] == 0
    main(base + ["--tokenizer", "bpe", "--out", str(tmp_path / "e"), "--override", ctx])
    assert json.loads((tmp_path / "e" / "meta.json").read_text())["block_size"] == 64  # BPE keeps block_size


def test_bible_config_byte_context():
    from scdg.config import apply_tokenizer_context, load_config

    for path in ("bible.yaml", "robustness_llama.yaml"):
        bpe = apply_tokenizer_context(load_config(ROOT / "configs" / path, {"tokenizer": {"kind": "bpe"}}))
        byte = apply_tokenizer_context(load_config(ROOT / "configs" / path, {"tokenizer": {"kind": "byte"}}))
        assert bpe.model.block_size == 1024 and byte.model.block_size == 6144


@pytest.mark.parametrize("backend", ["torch", "mlx"])
def test_interrupted_run_resumes_to_identical_curve(tmp_path, monkeypatch, backend):
    """A run that crashes after a checkpoint and resumes gives the same curve as an uninterrupted
    run, with dropout on (RNG state is checkpointed) and on both backends (MLX resume used to crash)."""
    pytest.importorskip("mlx.core" if backend == "mlx" else "torch")
    import scdg.train as train_mod

    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_svo"]
    over = json.dumps({"model": {"dropout": 0.1}, "train": {"checkpoint_minutes": 0}})  # checkpoint every step
    base = ["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
            "--backend", backend, "--max-steps", "8", "--override", over]

    def curve(out):
        # train_loss is a mean over the steps since the last evaluation, so it is not compared
        return [(r["step"], r["test_bits_total"], *r["verse_bits"])
                for r in map(json.loads, (out / "curve.jsonl").read_text().splitlines())]

    main(base + ["--out", str(tmp_path / "full")])

    real = train_mod.make_trainer

    def crashing(*a, **k):
        tr = real(*a, **k)
        step, n = tr.train_step, [0]

        def train_step(batch):
            n[0] += 1
            if n[0] == 6:
                raise KeyboardInterrupt("simulated crash")
            return step(batch)

        tr.train_step = train_step
        return tr

    out = tmp_path / "resumed"
    monkeypatch.setattr(train_mod, "make_trainer", crashing)
    with pytest.raises(KeyboardInterrupt):
        main(base + ["--out", str(out)])
    monkeypatch.setattr(train_mod, "make_trainer", real)
    assert json.loads((out / "_work" / "checkpoint" / "meta.json").read_text())["step"] == 5
    main(base + ["--out", str(out)])
    full, resumed = curve(tmp_path / "full"), curve(out)
    assert [r[0] for r in resumed] == [r[0] for r in full] == [0, 2, 4, 6, 8]
    np = pytest.importorskip("numpy")
    for a, b in zip(full, resumed):
        assert a[0] == b[0] and np.allclose(a[1:], b[1:], rtol=1e-6, atol=0), (a, b)


def test_test_split_guard_without_tag(monkeypatch):
    import pytest
    from scdg import train as tr

    monkeypatch.delenv(tr.ALLOW_UNTAGGED_ENV, raising=False)
    monkeypatch.setattr(tr, "prereg_tag_present", lambda tag=tr.PREREG_TAG: False)
    with pytest.raises(SystemExit):
        tr.check_test_split_allowed("test")
    assert tr.check_test_split_allowed("dev") is False
    monkeypatch.setattr(tr, "prereg_tag_present", lambda tag=tr.PREREG_TAG: True)
    assert tr.check_test_split_allowed("test") is False
    monkeypatch.setattr(tr, "prereg_tag_present", lambda tag=tr.PREREG_TAG: False)
    monkeypatch.setenv(tr.ALLOW_UNTAGGED_ENV, "1")
    assert tr.check_test_split_allowed("test") is True


def test_meta_records_data_hashes_shared_by_tokenizers_and_seeds(tmp_path):
    pytest.importorskip("torch")
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_svo"]
    metas = []
    for tok, seed in (("byte", 0), ("bpe", 1)):
        out = tmp_path / f"{tok}{seed}"
        main(["--data", str(d), "--tokenizer", tok, "--config", str(ROOT / "configs/smoke.yaml"), "--backend",
              "torch", "--max-steps", "2", "--seed", str(seed), "--out", str(out), "--eval-split", "test",
              "--allow-truncation"])
        metas.append(json.loads((out / "meta.json").read_text()))
    assert metas[0]["data_sha256"] == metas[1]["data_sha256"]
    assert set(metas[0]["data_sha256"]) == {"train", "test"} and len(metas[0]["data_sha256"]["train"]) == 64
