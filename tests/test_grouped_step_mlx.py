"""The MLX trainer's length-grouped step (default) must reproduce the padded step: same dropout masks
and RNG stream, and the same loss, parameters and evaluation to float rounding; compiled and eager
steps must agree too."""

import json

import numpy as np
import pytest

from scdg.data import make_batch
from scdg.grouping import length_groups
from scdg.toy import write_toy_corpus
from scdg.train import main

from conftest import ROOT

mx = pytest.importorskip("mlx.core")

from mlx.utils import tree_flatten  # noqa: E402

from scdg.backend_mlx import MLXTrainer  # noqa: E402
from scdg.config import ModelConfig, RunConfig, TrainConfig  # noqa: E402
from scdg.model_mlx import GPT, Llama, dropout_masks  # noqa: E402


def _cfg(arch="gpt2", dropout=0.1):
    return RunConfig(
        model=ModelConfig(arch=arch, vocab_size=300, block_size=256, n_layer=2, n_head=2, n_embd=32,
                          dropout=dropout),
        train=TrainConfig(batch_size=8, length_bucket=32),
        backend="mlx",
    )


def _batch(seed=0, B=8, lo=3, hi=200):
    rng = np.random.default_rng(seed)
    docs = [rng.integers(1, 300, rng.integers(lo, hi)).astype(np.int32) for _ in range(B)]
    return make_batch(docs, 256, 32, pad_id=0)


def test_length_groups_respect_allowed_sizes():
    rng = np.random.default_rng(0)
    sizes = (1, 2, 4, 8, 16, 32)
    for _ in range(50):
        lengths = rng.integers(1, 6000, rng.integers(1, 33))
        groups = length_groups(lengths, 192, 1e6, align=64, sizes=sizes)
        assert sorted(np.concatenate([r for r, _ in groups]).tolist()) == list(range(len(lengths)))
        for r, t in groups:
            assert len(r) in sizes and t % 64 == 0 and t >= lengths[r].max()


@pytest.mark.parametrize("model_cls,arch", [(GPT, "gpt2"), (Llama, "llama")])
def test_dropout_masks_reproduce_dropout_exactly(model_cls, arch):
    cfg = _cfg(arch).model
    mx.random.seed(0)
    m = model_cls(cfg)
    m.train()
    x = mx.random.randint(0, 300, (5, 64))
    mx.random.seed(1)
    a = m(x)
    mx.eval(a)
    state_a = np.array(mx.random.state[0])
    mx.random.seed(1)
    b = m(x, dropout_masks(m, 5, 64))
    mx.eval(b)
    assert np.array_equal(np.array(a), np.array(b))  # bit-identical masks
    assert np.array_equal(state_a, np.array(mx.random.state[0]))  # same amount of RNG consumed


def _trainer(monkeypatch, arch, dropout, grouped, compiled):
    monkeypatch.setenv("SCDG_GROUPED", grouped)
    monkeypatch.setenv("SCDG_MLX_COMPILE", compiled)
    monkeypatch.setenv("SCDG_GROUP_OVERHEAD", "1e3")  # several groups even at this toy width
    tr = MLXTrainer(_cfg(arch, dropout), seed=0, total_steps=10)
    losses = [tr.train_step(_batch(s)) for s in range(3)]
    return tr, losses, np.array(mx.random.state[0])


@pytest.mark.parametrize("arch,dropout", [("gpt2", 0.1), ("gpt2", 0.0), ("llama", 0.1)])
@pytest.mark.parametrize("compiled", ["1", "0"])
def test_grouped_step_matches_padded_step(monkeypatch, arch, dropout, compiled):
    p, lp, rp = _trainer(monkeypatch, arch, dropout, "0", compiled)
    g, lg, rg = _trainer(monkeypatch, arch, dropout, "1", compiled)
    assert p.step_impl.startswith("padded") and g.step_impl.startswith("length-grouped")
    assert len(g._groups(_batch(0))) > 1  # the test exercises more than one group
    assert np.array_equal(rp, rg)  # identical RNG stream after three steps
    assert np.allclose(lp, lg, rtol=1e-5, atol=0), (lp, lg)
    pp, pg = dict(tree_flatten(p.model.parameters())), dict(tree_flatten(g.model.parameters()))
    for k in pp:
        assert np.allclose(np.array(pp[k]), np.array(pg[k]), rtol=1e-4, atol=1e-6), k
    eb = _batch(99)
    assert np.allclose(p.doc_nats(eb), g.doc_nats(eb), rtol=1e-5, atol=0)


def test_compiled_step_matches_eager_step(monkeypatch):
    c, lc, rc = _trainer(monkeypatch, "gpt2", 0.1, "1", "1")
    e, le, re_ = _trainer(monkeypatch, "gpt2", 0.1, "1", "0")
    assert np.array_equal(rc, re_)
    assert np.allclose(lc, le, rtol=1e-5, atol=0), (lc, le)
    eb = _batch(99)
    assert np.allclose(c.doc_nats(eb), e.doc_nats(eb), rtol=1e-5, atol=0)


def test_grouped_run_matches_padded_run(tmp_path, monkeypatch):
    """End to end with dropout: per-verse test bits of the two step implementations agree."""
    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_sov"]
    over = json.dumps({"model": {"dropout": 0.1}})
    runs = {}
    for grouped in ("0", "1"):
        monkeypatch.setenv("SCDG_GROUPED", grouped)
        out = tmp_path / f"g{grouped}"
        main(["--data", str(d), "--tokenizer", "byte", "--config", str(ROOT / "configs/smoke.yaml"),
              "--backend", "mlx", "--max-steps", "12", "--override", over, "--out", str(out)])
        runs[grouped] = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
        assert json.loads((out / "meta.json").read_text())["train_step"] == (
            "length-grouped" if grouped == "1" else "padded")
    for a, b in zip(runs["0"], runs["1"]):
        assert a["step"] == b["step"]
        assert np.allclose(a["verse_bits"], b["verse_bits"], rtol=1e-4, atol=2e-3), (a["step"],)
        assert abs(a["test_bits_total"] - b["test_bits_total"]) <= 1e-5 * a["test_bits_total"]
