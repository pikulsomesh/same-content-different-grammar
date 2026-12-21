import numpy as np
import pytest

from scdg.config import ModelConfig

from conftest import ROOT

CFG = ModelConfig(vocab_size=50, block_size=32, n_layer=2, n_head=2, n_embd=16)


def test_mlx_forward_and_causality():
    mx = pytest.importorskip("mlx.core")
    from scdg.model_mlx import GPT

    mx.random.seed(0)
    m = GPT(CFG)
    x = mx.array(np.random.default_rng(0).integers(0, 50, (2, 10)))
    y = m(x)
    assert y.shape == (2, 10, 50)
    x2 = np.array(x)
    x2[:, 7:] = 3  # changing future tokens must not change earlier logits
    y2 = m(mx.array(x2))
    assert np.allclose(np.array(y)[:, :7], np.array(y2)[:, :7], atol=1e-5)


def test_mlx_and_torch_match_with_same_weights():
    mx = pytest.importorskip("mlx.core")
    torch = pytest.importorskip("torch")
    from mlx.utils import tree_flatten

    from scdg.model_mlx import GPT as MGPT
    from scdg.model_torch import GPT as TGPT

    m = MGPT(CFG)
    t = TGPT(CFG).eval()
    weights = {k: torch.from_numpy(np.array(v)) for k, v in tree_flatten(m.parameters())}
    t_names = set(t.state_dict())
    assert set(weights) == t_names, set(weights) ^ t_names
    t.load_state_dict(weights)
    x = np.random.default_rng(1).integers(0, 50, (2, 12))
    ym = np.array(m(mx.array(x)))
    yt = t(torch.from_numpy(x)).detach().numpy()
    assert np.allclose(ym, yt, atol=1e-4), np.abs(ym - yt).max()
    assert m.num_params() == t.num_params()


def test_bible_config_size():
    torch = pytest.importorskip("torch")
    from scdg.config import load_config
    from scdg.model_torch import GPT

    base = load_config(ROOT / "configs/bible.yaml")
    # frozen 4x128: 1,448,704 (BPE 4,096, 1,024 positions); ~1.61M (bytes, 6,144 positions)
    for vocab, block, lo, hi in [(4096, base.model.block_size, 1.0e6, 3.0e6), (257, base.model.byte_block_size, 1.0e6, 3.0e6)]:
        cfg = load_config(ROOT / "configs/bible.yaml")
        cfg.model.vocab_size, cfg.model.block_size = vocab, block
        n = GPT(cfg.model).num_params()
        assert lo < n < hi, (vocab, n)  # brief: Bible arm models ~1-3M parameters
