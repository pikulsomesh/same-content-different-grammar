"""Llama-style robustness model (brief §10): MLX/PyTorch parity, causality, parameter matching."""

import csv
import json

import numpy as np
import pytest

from scdg.config import ModelConfig, gpt2_core_params, llama_core_params, llama_ffn_hidden, load_config

from conftest import ROOT

CFG = ModelConfig(arch="llama", vocab_size=50, block_size=32, n_layer=2, n_head=2, n_embd=16)


def test_unknown_arch_rejected():
    with pytest.raises(ValueError):
        ModelConfig(arch="mamba")


@pytest.mark.parametrize(
    "layers,width,bias", [(4, 192, True), (8, 320, True), (2, 16, True), (4, 192, False), (12, 512, True)]
)
def test_ffn_hidden_parameter_matches_gpt2(layers, width, bias):
    cfg = ModelConfig(arch="llama", n_layer=layers, n_head=4, n_embd=width, bias=bias)
    h = llama_ffn_hidden(cfg)
    assert abs(h - 8 * width / 3) < 6  # SwiGLU sits near 8/3 x width (Llama convention)
    gpt, llama = gpt2_core_params(cfg), llama_core_params(cfg, h)
    assert abs(llama - gpt) <= 3 * width * layers / 2  # within half a SwiGLU unit
    if width >= 192:
        assert abs(llama - gpt) / gpt < 0.005, (gpt, llama)
    # the chosen width is the best integer: one more or one less is no closer
    for other in (h - 1, h + 1):
        assert abs(llama_core_params(cfg, other) - gpt) >= abs(llama - gpt)


def test_explicit_ffn_hidden_wins():
    assert llama_ffn_hidden(ModelConfig(arch="llama", n_embd=64, ffn_hidden=100)) == 100


@pytest.mark.parametrize("mod", ["scdg.model_torch", "scdg.model_mlx"])
def test_core_param_formulas_match_modules(mod):
    pytest.importorskip("torch" if mod.endswith("torch") else "mlx.core")
    import importlib

    m = importlib.import_module(mod)
    for arch in ("gpt2", "llama"):
        cfg = ModelConfig(arch=arch, vocab_size=300, block_size=64, n_layer=3, n_head=4, n_embd=48)
        model = m.build_model(cfg)
        emb = cfg.vocab_size * cfg.n_embd + (cfg.block_size * cfg.n_embd if arch == "gpt2" else 0)
        want = gpt2_core_params(cfg) if arch == "gpt2" else llama_core_params(cfg, llama_ffn_hidden(cfg))
        assert model.num_params() - emb == want, (arch, model.num_params() - emb, want)


def test_torch_llama_causal_and_no_position_table():
    torch = pytest.importorskip("torch")
    from scdg.model_torch import Llama

    torch.manual_seed(0)
    m = Llama(CFG).eval()
    names = set(m.state_dict())
    assert not any("wpe" in n or n.endswith("bias") for n in names)
    x = torch.from_numpy(np.random.default_rng(0).integers(0, 50, (2, 10)))
    y = m(x)
    assert y.shape == (2, 10, 50)
    x2 = x.clone()
    x2[:, 7:] = 3
    assert torch.allclose(m(x2)[:, :7], y[:, :7], atol=1e-5)


def test_torch_rope_is_relative():
    # RoPE: the q.k score depends only on the offset between positions, not on absolute position.
    torch = pytest.importorskip("torch")
    from scdg.model_torch import apply_rope, rope_tables

    g = torch.Generator().manual_seed(0)
    q, k = torch.randn(8, generator=g), torch.randn(8, generator=g)
    cos, sin = rope_tables(20, 8, 10000.0)
    rq = lambda p: apply_rope(q, cos[p], sin[p])
    rk = lambda p: apply_rope(k, cos[p], sin[p])
    assert torch.allclose(rq(5) @ rk(2), rq(15) @ rk(12), atol=1e-5)
    assert not torch.allclose(rq(5) @ rk(2), rq(5) @ rk(4), atol=1e-3)


def test_mlx_llama_causal():
    mx = pytest.importorskip("mlx.core")
    from scdg.model_mlx import Llama

    mx.random.seed(0)
    m = Llama(CFG)
    x = np.random.default_rng(0).integers(0, 50, (2, 10))
    y = np.array(m(mx.array(x)))
    x2 = x.copy()
    x2[:, 7:] = 3
    assert np.allclose(np.array(m(mx.array(x2)))[:, :7], y[:, :7], atol=1e-5)


def test_mlx_and_torch_llama_match_with_same_weights():
    mx = pytest.importorskip("mlx.core")
    torch = pytest.importorskip("torch")
    from mlx.utils import tree_flatten

    from scdg.model_mlx import Llama as MLlama
    from scdg.model_torch import Llama as TLlama

    mx.random.seed(1)
    m = MLlama(CFG)
    t = TLlama(CFG).eval()
    weights = {k: torch.from_numpy(np.array(v)) for k, v in tree_flatten(m.parameters())}
    t_names = set(t.state_dict())
    assert set(weights) == t_names, set(weights) ^ t_names
    t.load_state_dict(weights)
    x = np.random.default_rng(1).integers(0, 50, (2, 12))
    ym = np.array(m(mx.array(x)))
    yt = t(torch.from_numpy(x)).detach().numpy()
    assert np.allclose(ym, yt, atol=1e-4), np.abs(ym - yt).max()
    assert m.num_params() == t.num_params()


def test_mlx_init_matches_gpt2_recipe():
    mx = pytest.importorskip("mlx.core")
    from mlx.utils import tree_flatten

    from scdg.model_mlx import Llama

    mx.random.seed(0)
    cfg = ModelConfig(arch="llama", vocab_size=500, n_layer=4, n_head=4, n_embd=64)
    p = dict(tree_flatten(Llama(cfg).parameters()))
    assert np.allclose(np.array(p["ln_f.weight"]), 1.0) and np.allclose(np.array(p["h.0.ln_1.weight"]), 1.0)
    assert abs(float(np.array(p["wte.weight"]).std()) - 0.02) < 0.002
    assert abs(float(np.array(p["h.0.mlp.c_proj.weight"]).std()) - 0.02 / np.sqrt(8)) < 0.001


def test_robustness_config_inherits_bible_and_matches_size():
    torch = pytest.importorskip("torch")
    from scdg.model_torch import build_model

    bible = load_config(ROOT / "configs/bible.yaml")
    rob = load_config(ROOT / "configs/robustness_llama.yaml")
    assert rob.model.arch == "llama" and bible.model.arch == "gpt2"
    # everything except the decoder type is inherited from the Bible arm
    rb, bb = rob.to_dict(), bible.to_dict()
    for k in ("arch", "ffn_hidden", "rope_base", "norm_eps"):
        rb["model"].pop(k), bb["model"].pop(k)
    assert rb == bb
    for vocab in (4096, 257):
        bible.model.vocab_size = rob.model.vocab_size = vocab
        g, l = build_model(bible.model).num_params(), build_model(rob.model).num_params()
        pos = bible.model.block_size * bible.model.n_embd
        assert abs((g - pos) - l) / l < 0.005, (vocab, g, l)  # matched outside the position table


def test_config_base_cycle_and_override(tmp_path):
    (tmp_path / "a.yaml").write_text("base: b.yaml\n")
    (tmp_path / "b.yaml").write_text("base: a.yaml\n")
    with pytest.raises(ValueError):
        load_config(tmp_path / "a.yaml")
    (tmp_path / "p.yaml").write_text("model: {n_layer: 3, n_embd: 64}\ntrain: {lr: 0.002}\n")
    (tmp_path / "c.yaml").write_text("base: p.yaml\nmodel: {n_embd: 32}\n")
    cfg = load_config(tmp_path / "c.yaml", {"train": {"lr": 0.003}})
    assert (cfg.model.n_layer, cfg.model.n_embd, cfg.train.lr) == (3, 32, 0.003)


def test_robustness_languages_are_primary_bible_languages():
    sel = {r["lang"]: r for r in csv.DictReader(open(ROOT / "data/bible/selection.csv"))}
    rows = list(csv.DictReader(open(ROOT / "data/bible/robustness12.csv")))
    assert len(rows) == 12 and len({r["lang"] for r in rows}) == 12
    for r in rows:
        assert sel[r["lang"]]["status"] == "primary" and sel[r["lang"]]["family"] == r["family"]
    assert {"eng", "tur", "cmn"} <= {r["lang"] for r in rows}  # the pooled-sweep languages
    assert len({r["family"] for r in rows}) >= 9


@pytest.mark.parametrize("backend", ["mlx", "torch"])
def test_llama_trains_end_to_end(tmp_path, backend):
    pytest.importorskip("mlx.core" if backend == "mlx" else "torch")
    from scdg.toy import write_toy_corpus
    from scdg.train import main

    d = write_toy_corpus(tmp_path / "data", n_train=64, n_test=8)["toy_sov"]
    out = tmp_path / "run"
    main(["--data", str(d), "--tokenizer", "bpe", "--config", str(ROOT / "configs/smoke.yaml"),
          "--backend", backend, "--out", str(out), "--max-steps", "6",
          "--override", json.dumps({"model": {"arch": "llama"}})])
    curve = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
    assert curve[-1]["step"] == 6
    meta = json.loads((out / "meta.json").read_text())
    assert json.dumps(meta).count('"llama"') >= 1  # the run records which decoder it used
