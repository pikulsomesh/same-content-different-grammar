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
