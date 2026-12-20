import numpy as np

from scdg.data import EpochBatcher, eval_batches, lr_at, make_batch


def test_make_batch_shapes_and_mask():
    docs = [np.array([9, 1, 2, 9]), np.array([9, 3, 9])]
    b = make_batch(docs, block_size=16, bucket=4, pad_id=0)
    assert b.inputs.shape == (2, 4)
    assert b.mask.sum() == 3 + 2
    assert list(b.targets[0, :3]) == [1, 2, 9]


def test_truncation_counted():
    b = make_batch([np.arange(20)], block_size=8, bucket=4, pad_id=0)
    assert b.inputs.shape == (1, 8) and b.n_truncated == 1


def test_batcher_deterministic_and_covers_epoch():
    docs = [np.array([i]) for i in range(10)]
    a, b = EpochBatcher(docs, 3, seed=1), EpochBatcher(docs, 3, seed=1)
    assert a.steps_per_epoch == 3
    seen = np.concatenate([a.indices(s) for s in range(3)])
    assert len(set(seen)) == 9
    assert all((a.indices(s) == b.indices(s)).all() for s in [5, 0, 4])  # resume-safe
    assert not (a.indices(0) == a.indices(3)).all()  # reshuffled next epoch


def test_eval_batches_cover_all():
    docs = [np.zeros(n) for n in [5, 2, 9, 1]]
    idx = np.concatenate([i for i, _ in eval_batches(docs, 3)])
    assert sorted(idx) == [0, 1, 2, 3]


def test_lr_schedule():
    assert lr_at(0, 1.0, 10, 100, 0.1) == 0.0
    assert abs(lr_at(10, 1.0, 10, 100, 0.1) - 1.0) < 1e-9
    assert abs(lr_at(100, 1.0, 10, 100, 0.1) - 0.1) < 1e-9


def test_eval_rows_score_every_target_exactly_once():
    from scdg.data import eval_rows, make_eval_batch

    rng = np.random.default_rng(0)
    for n, block in [(5, 8), (9, 8), (10, 8), (37, 8), (100, 16), (17, 4)]:
        d = rng.integers(1, 50, size=n)
        rows = eval_rows([d], block)
        assert all(len(r.inputs) <= block for r in rows)
        scored = []
        for r in rows:
            # the window is a contiguous slice: inputs[j] precedes targets[j] in the document
            start = r.start
            assert (d[start : start + len(r.inputs)] == r.inputs).all()
            assert (d[start + 1 : start + 1 + len(r.targets)] == r.targets).all()
            scored += list(range(start + 1 + r.score_from, start + 1 + len(r.targets)))
        assert scored == list(range(1, n)), (n, block)
        b = make_eval_batch(rows, block, 4, pad_id=0)
        assert b.mask.sum() == n - 1


def test_long_documents_are_not_truncated_at_eval():
    torch = __import__("pytest").importorskip("torch")
    from scdg.backend_torch import TorchTrainer
    from scdg.config import load_config
    from scdg.train import evaluate

    cfg = load_config(overrides={"model": {"block_size": 16, "n_layer": 1, "n_head": 1, "n_embd": 8,
                                           "vocab_size": 20}, "train": {"length_bucket": 4}})
    tr = TorchTrainer(cfg, seed=0, total_steps=1, device="cpu")
    d = np.random.default_rng(1).integers(1, 20, size=60).astype(np.int32)
    full, head = evaluate(tr, [d, d[:17]], cfg)
    # the untrained model pays about log2(20) bits for each of the 59 targets, not only the first 16
    assert full > 3 * head
    assert abs(full / 59 - head / 16) < 0.5
