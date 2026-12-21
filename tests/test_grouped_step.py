"""The length-grouped training step (``TorchTrainer``, default) must reproduce the padded step: same
dropout masks and RNG stream, and the same loss, gradients and evaluation to float rounding."""

import json

import numpy as np
import pytest

from scdg.data import make_batch
from scdg.toy import write_toy_corpus
from scdg.train import main

from conftest import ROOT

torch = pytest.importorskip("torch")

from scdg.backend_torch import TorchTrainer, length_groups  # noqa: E402
from scdg.config import ModelConfig, RunConfig, TrainConfig  # noqa: E402
from scdg.model_torch import GPT, Llama, dropout_noise  # noqa: E402


def _cfg(arch="gpt2", dropout=0.1):
    return RunConfig(
        model=ModelConfig(arch=arch, vocab_size=300, block_size=256, n_layer=2, n_head=2, n_embd=32,
                          dropout=dropout),
        train=TrainConfig(batch_size=8, length_bucket=32),
        backend="torch",
    )


def _batch(seed=0, B=8, lo=3, hi=200):
    rng = np.random.default_rng(seed)
    docs = [rng.integers(1, 300, rng.integers(lo, hi)).astype(np.int32) for _ in range(B)]
    return make_batch(docs, 256, 32, pad_id=0)


def test_length_groups_cover_every_row_once():
    rng = np.random.default_rng(0)
    for _ in range(50):
        lengths = rng.integers(1, 6000, rng.integers(1, 40))
        groups = length_groups(lengths, 192, 3e5)
        rows = np.concatenate([r for r, _ in groups])
        assert sorted(rows.tolist()) == list(range(len(lengths)))
        for r, t in groups:
            assert t >= lengths[r].max() and t % 8 == 0


@pytest.mark.parametrize("model_cls,arch", [(GPT, "gpt2"), (Llama, "llama")])
def test_dropout_noise_reproduces_dropout_exactly(model_cls, arch):
    cfg = _cfg(arch).model
    torch.manual_seed(0)
    m = model_cls(cfg).train()
    x = torch.randint(0, 300, (5, 64))
    torch.manual_seed(1)
    a = m(x)
    state_a = torch.get_rng_state()
    torch.manual_seed(1)
    b = m(x, dropout_noise(m, 5, 64))
    assert torch.equal(a, b)  # bit-identical masks
    assert torch.equal(state_a, torch.get_rng_state())  # same amount of RNG consumed


@pytest.mark.parametrize("arch,dropout", [("gpt2", 0.1), ("gpt2", 0.0), ("llama", 0.1)])
def test_grouped_step_matches_padded_step(monkeypatch, arch, dropout):
    trainers = {}
    for grouped in ("0", "1"):
        monkeypatch.setenv("SCDG_GROUPED", grouped)
        tr = TorchTrainer(_cfg(arch, dropout), seed=0, total_steps=10, device="cpu")
        losses = [tr.train_step(_batch(s)) for s in range(3)]
        trainers[grouped] = (tr, losses, torch.get_rng_state())
    (p, lp, rp), (g, lg, rg) = trainers["0"], trainers["1"]
    assert p.step_impl == "padded" and g.step_impl == "length-grouped"
    assert torch.equal(rp, rg)  # identical RNG stream after three steps
    assert np.allclose(lp, lg, rtol=1e-5, atol=0), (lp, lg)
    for (n, a), (_, b) in zip(p.model.named_parameters(), g.model.named_parameters()):
        assert torch.allclose(a, b, rtol=1e-4, atol=1e-6), (n, (a - b).abs().max())
        assert torch.allclose(a.grad, b.grad, rtol=1e-3, atol=1e-6), (n, (a.grad - b.grad).abs().max())
    eb = _batch(99)
    assert np.allclose(p.doc_nats(eb), g.doc_nats(eb), rtol=1e-5, atol=0)


def test_grouped_run_matches_padded_run(tmp_path, monkeypatch):
    """End to end with dropout: per-verse test bits of the two step implementations agree."""
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_sov"]
    over = json.dumps({"model": {"dropout": 0.1}})
    runs = {}
    for grouped in ("0", "1"):
        monkeypatch.setenv("SCDG_GROUPED", grouped)
        out = tmp_path / f"g{grouped}"
        main(["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
              "--backend", "torch", "--max-steps", "12", "--override", over, "--out", str(out)])
        runs[grouped] = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
        assert json.loads((out / "meta.json").read_text())["train_step"] == (
            "length-grouped" if grouped == "1" else "padded")
    for a, b in zip(runs["0"], runs["1"]):
        assert a["step"] == b["step"]
        assert np.allclose(a["verse_bits"], b["verse_bits"], rtol=1e-4, atol=2e-3), (a["step"],)
        assert abs(a["test_bits_total"] - b["test_bits_total"]) <= 1e-5 * a["test_bits_total"]
