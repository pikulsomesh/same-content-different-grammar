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
