import importlib.util
import json
import math

import numpy as np
import pytest

from scdg.evaldata.checkpoint import CheckpointScorer, load_scorer
from scdg.tokenizers import ByteTokenizer


class UniformTrainer:
    """doc_nats for a model that is uniform over the byte vocabulary (257 symbols)."""

    def doc_nats(self, batch):
        return batch.mask.sum(1).astype(np.float64) * math.log(257)


@pytest.mark.parametrize("block", [4, 6, 64])
def test_windows_score_every_target_token_once(block):
    s = CheckpointScorer(UniformTrainer(), ByteTokenizer(), block_size=block, batch_size=3)
    bits = s.surprisal_bits(["abcdefghij", "é", "xy"], ["context here", None, "c"])
    # text bytes + closing EOS, whatever the context or window
    assert bits == pytest.approx([(n + 1) * math.log2(257) for n in (10, 2, 2)])


BACKEND = next((b for b, m in (("mlx", "mlx.core"), ("torch", "torch")) if importlib.util.find_spec(m.split(".")[0])), None)


@pytest.mark.skipif(BACKEND is None, reason="needs MLX or PyTorch")
def test_matches_training_eval(tmp_path):
    from scdg.data import load_split
    from scdg.toy import write_toy_corpus
    from scdg.train import main as train_main
    from conftest import ROOT

    d = next(iter(write_toy_corpus(tmp_path / "data").values()))
    run = tmp_path / "run"
    train_main(["--data", str(d), "--tokenizer", "byte", "--seed", "0", "--backend", BACKEND,
                "--config", str(ROOT / "configs" / "smoke.yaml"), "--out", str(run), "--keep-checkpoint"])
    final = [json.loads(l) for l in (run / "curve.jsonl").read_text().splitlines()][-1]
    scorer = load_scorer(str(run))
    bits = scorer.surprisal_bits(load_split(d, "test").texts)
    assert sum(bits) == pytest.approx(final["test_bits_total"], rel=1e-4)
