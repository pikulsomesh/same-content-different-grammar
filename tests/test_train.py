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
