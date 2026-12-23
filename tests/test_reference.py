"""Independent reference checks: the PyTorch models against Hugging Face ``transformers`` with copied
weights (random weights, no download), verse bits against a per-verse reference computation, and
the MLX trainer against the PyTorch trainer step for step.

These guard the numbers every analysis rests on: a wrong weight layout, attention mask, GELU
variant, RoPE layout, target shift, padding leak or sliding-window bookkeeping shows up here.
"""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from scdg.config import ModelConfig, RunConfig, llama_ffn_hidden
from scdg.data import EpochBatcher, make_batch

torch = pytest.importorskip("torch")
F = torch.nn.functional
LN2 = math.log(2.0)


def _perturb(model):
    """Random norms and biases, so a mis-mapped LayerNorm/RMSNorm or bias cannot hide behind init values."""
    g = torch.Generator().manual_seed(0)
    with torch.no_grad():
        for n, p in model.named_parameters():
            if p.dim() == 1:
                base = 1.0 if ".ln_" in n or n.startswith("ln_") else 0.0
                p.copy_(base + 0.3 * torch.randn(p.shape, generator=g))
            else:
                p.mul_(3.0)


def _hf_gpt2(m, cfg):
    tf = pytest.importorskip("transformers")
    hc = tf.GPT2Config(vocab_size=cfg.vocab_size, n_positions=cfg.block_size, n_embd=cfg.n_embd,
                       n_layer=cfg.n_layer, n_head=cfg.n_head, activation_function="gelu_new",
                       resid_pdrop=0.0, embd_pdrop=0.0, attn_pdrop=0.0, layer_norm_epsilon=1e-5,
                       tie_word_embeddings=True, bos_token_id=None, eos_token_id=None)
    hf = tf.GPT2LMHeadModel(hc).eval()
    sd = {}
    for k, v in m.state_dict().items():
        if k.endswith(("c_attn.weight", "c_proj.weight", "c_fc.weight")):
            v = v.t()  # HF Conv1D stores (in, out)
        sd["transformer." + k] = v
    sd["lm_head.weight"] = m.wte.weight
    missing, unexpected = hf.load_state_dict(sd, strict=False)
    assert not [k for k in missing if not k.endswith(("attn.bias", "masked_bias"))] and not unexpected
    return hf


def _hf_llama(m, cfg):
    tf = pytest.importorskip("transformers")
    C = cfg.n_embd
    hc = tf.LlamaConfig(vocab_size=cfg.vocab_size, hidden_size=C, intermediate_size=llama_ffn_hidden(cfg),
                        num_hidden_layers=cfg.n_layer, num_attention_heads=cfg.n_head,
                        num_key_value_heads=cfg.n_head, rms_norm_eps=cfg.norm_eps,
                        max_position_embeddings=cfg.block_size, tie_word_embeddings=True,
                        attention_bias=False, mlp_bias=False, rope_theta=cfg.rope_base,
                        rope_parameters={"rope_type": "default", "rope_theta": cfg.rope_base},
                        bos_token_id=None, eos_token_id=None)
    hf = tf.LlamaForCausalLM(hc).eval()
    sd = {"model.embed_tokens.weight": m.wte.weight, "model.norm.weight": m.ln_f.weight,
          "lm_head.weight": m.wte.weight}
    for i, b in enumerate(m.h):
        p, W = f"model.layers.{i}.", b.attn.c_attn.weight
        sd[p + "self_attn.q_proj.weight"] = W[:C]
        sd[p + "self_attn.k_proj.weight"] = W[C:2 * C]
        sd[p + "self_attn.v_proj.weight"] = W[2 * C:]
        sd[p + "self_attn.o_proj.weight"] = b.attn.c_proj.weight
        sd[p + "mlp.gate_proj.weight"] = b.mlp.w_gate.weight
        sd[p + "mlp.up_proj.weight"] = b.mlp.w_up.weight
        sd[p + "mlp.down_proj.weight"] = b.mlp.c_proj.weight
        sd[p + "input_layernorm.weight"] = b.ln_1.weight
        sd[p + "post_attention_layernorm.weight"] = b.ln_2.weight
    missing, unexpected = hf.load_state_dict(sd, strict=False)
    assert not missing and not unexpected, (missing, unexpected)
    return hf


def _hf_bits(hf, d, start=0, end=None, score_from=0):
    """Bits of targets d[start+1+score_from : end+1] given inputs d[start:end], computed in float64."""
    end = len(d) - 1 if end is None else end
    x = torch.tensor(d[None, start:end], dtype=torch.long)
    y = torch.tensor(d[start + 1:end + 1], dtype=torch.long)
    with torch.no_grad():
        lp = F.log_softmax(hf(x).logits[0].double(), -1)
    return float(-lp[torch.arange(len(y)), y][score_from:].sum() / LN2)


class _Scorer:
    """``TorchTrainer.doc_nats`` on a given model, as ``train.evaluate`` calls it."""

    def __init__(self, model, grouped=True):
        from scdg.backend_torch import TorchTrainer

        self.model, self.device = model, torch.device("cpu")
        self.cfg = SimpleNamespace(model=model.cfg)
        self.grouped, self.group_overhead = grouped, TorchTrainer.group_overhead  # as in a run
        self._tensors = TorchTrainer._tensors.__get__(self)
        self._groups = TorchTrainer._groups.__get__(self)
        self.doc_nats = TorchTrainer.doc_nats.__get__(self)
        self.amp = ""
        self._autocast = TorchTrainer._autocast.__get__(self)
        self._logits = TorchTrainer._logits.__get__(self)


def _model(arch, T, V):
    from scdg.model_torch import build_model

    cfg = ModelConfig(arch=arch, vocab_size=V, block_size=T, n_layer=2, n_head=4, n_embd=32, dropout=0.0)
    torch.manual_seed(0)
    m = build_model(cfg).eval()
    _perturb(m)
    return m, cfg, (_hf_gpt2 if arch == "gpt2" else _hf_llama)(m, cfg)


def _docs(V, lengths, seed=0):
    rng = np.random.default_rng(seed)
    eos = V - 1
    return [np.asarray([eos, *rng.integers(0, V - 1, n), eos], dtype=np.int32) for n in lengths]


@pytest.mark.parametrize("arch", ["gpt2", "llama"])
def test_logits_and_loss_match_transformers(arch):
    m, cfg, hf = _model(arch, 128, 300)
    x = torch.tensor(np.random.default_rng(1).integers(0, 300, (3, 128)), dtype=torch.long)
    with torch.no_grad():
        ours, ref = m(x), hf(x).logits
    assert (ours - ref).abs().max().item() < 1e-4
    with torch.no_grad():
        hf_loss = hf(x, labels=x).loss.item()  # HF shifts labels internally
    our_loss = F.cross_entropy(ours[:, :-1].flatten(0, 1), x[:, 1:].flatten()).item()
    assert abs(our_loss - hf_loss) < 1e-5


@pytest.mark.parametrize("grouped", [True, False])
@pytest.mark.parametrize("arch", ["gpt2", "llama"])
def test_verse_bits_match_per_verse_reference(arch, grouped):
    """train.evaluate (length-sorted, right-padded batches) == each verse scored alone by HF:
    no leakage across verses or from padding, first token and closing separator both scored."""
    import scdg.train as tr

    m, cfg, hf = _model(arch, 128, 300)
    docs = _docs(300, [0, 1, 2, 5, 31, 32, 33, 64, 100, 126, 127, 7])  # 127 + 1 targets = full context
    rc = RunConfig()
    rc.model, rc.train.eval_batch_size, rc.train.length_bucket = cfg, 5, 32
    ours = tr.evaluate(_Scorer(m, grouped), docs, rc)
    ref = np.array([_hf_bits(hf, d) for d in docs])
    assert np.allclose(ours, ref, rtol=1e-5, atol=1e-3), np.abs(ours - ref).max()


@pytest.mark.parametrize("grouped", [True, False])
def test_sliding_window_bits_match_reference(grouped):
    """Verses longer than the context: each target is scored once, in the first window that holds it."""
    import scdg.train as tr
    from scdg.data import eval_rows

    T = 32
    m, cfg, hf = _model("gpt2", T, 97)
    docs = _docs(97, [10, 31, 32, 33, 50, 100, 141])
    rc = RunConfig()
    rc.model, rc.train.eval_batch_size, rc.train.length_bucket = cfg, 3, 16
    ours = tr.evaluate(_Scorer(m, grouped), docs, rc)
    for d, got in zip(docs, ours):
        n, stride = len(d) - 1, T // 2
        starts = [0]
        while starts[-1] + T < n:
            starts.append(min(starts[-1] + stride, n - T))
        ref = sum(_hf_bits(hf, d, s, min(s + T, n), max(0, prev - s))
                  for s, prev in zip(starts, [0] + [s + T for s in starts[:-1]]))
        assert abs(ref - got) < 1e-3 + 1e-6 * ref, (n, ref, got)
        assert len(eval_rows([d], T)) == len(starts)


def test_padded_training_loss_matches_reference():
    m, cfg, hf = _model("gpt2", 64, 97)
    docs = _docs(97, [3, 20, 63, 64, 90])  # the last is cut at block_size in training
    b = make_batch(docs, 64, 16, pad_id=0)
    with torch.no_grad():
        lg = m(torch.tensor(b.inputs, dtype=torch.long))
    ce = F.cross_entropy(lg.flatten(0, 1), torch.tensor(b.targets, dtype=torch.long).flatten(), reduction="none")
    ours = float((ce.view(b.mask.shape) * torch.tensor(b.mask)).sum() / b.mask.sum())
    bits = sum(_hf_bits(hf, d[:65]) for d in docs)
    ntok = sum(min(len(d) - 1, 64) for d in docs)
    assert abs(ours - bits * LN2 / ntok) < 1e-5


@pytest.mark.parametrize("arch", ["gpt2", "llama"])
def test_mlx_and_torch_trainers_take_the_same_steps(arch):
    """Same initial weights and batches, dropout off: the two backends must follow the same loss
    curve and land on the same weights. Catches optimizer differences (MLX's Adam had no bias
    correction, unlike torch.optim.AdamW), schedule offsets and weight-decay grouping."""
    mx = pytest.importorskip("mlx.core")
    from mlx.utils import tree_flatten, tree_unflatten

    from scdg.backend_mlx import MLXTrainer
    from scdg.backend_torch import TorchTrainer

    cfg = RunConfig()
    cfg.model = ModelConfig(arch=arch, vocab_size=101, block_size=64, n_layer=2, n_head=4, n_embd=32, dropout=0.0)
    cfg.train.warmup_frac = 0.05
    total = 60
    t = TorchTrainer(cfg, 0, total, device="cpu")
    m = MLXTrainer(cfg, 0, total)
    m.model.update(tree_unflatten([(k, mx.array(v.detach().numpy())) for k, v in t.model.state_dict().items()]))
    mx.eval(m.model.parameters())
    docs = _docs(101, np.random.default_rng(2).integers(3, 60, 200))
    batcher = EpochBatcher(docs, 16, seed=0)
    lt, lm = [], []
    for s in range(total):
        batch = make_batch(batcher.get(s), 64, 16, pad_id=0)
        lt.append(t.train_step(batch))
        lm.append(m.train_step(batch))
    assert np.allclose(lt, lm, rtol=0, atol=2e-4), np.abs(np.subtract(lt, lm)).max()
    pm = dict(tree_flatten(m.model.parameters()))
    diff = max(np.abs(v.detach().numpy() - np.array(pm[k])).max() for k, v in t.model.state_dict().items())
    assert diff < 1e-3, diff
