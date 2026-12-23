"""CUDA/AMP switches in the torch trainer leave CPU runs unchanged (Colab GPU arms, scripts/colab)."""
import pytest

torch = pytest.importorskip("torch")

from test_grouped_step import _batch, _cfg  # noqa: E402

from scdg.backend_torch import TorchTrainer  # noqa: E402


def test_amp_request_ignored_off_cuda(monkeypatch, tmp_path):
    monkeypatch.setenv("SCDG_AMP", "fp16")
    tr = TorchTrainer(_cfg(dropout=0.0), seed=0, total_steps=4, device="cpu")
    assert tr.amp == "" and not tr.scaler.is_enabled()
    monkeypatch.delenv("SCDG_AMP")
    ref = TorchTrainer(_cfg(dropout=0.0), seed=0, total_steps=4, device="cpu")
    b = _batch()
    assert tr.train_step(b) == ref.train_step(b)
    tr.save(tmp_path / "ck", {})
    TorchTrainer(_cfg(dropout=0.0), seed=0, total_steps=4, device="cpu").load(tmp_path / "ck")
