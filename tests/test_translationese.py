import random

import pytest

pytest.importorskip("sklearn")

from scdg.naturalness.translationese import translationese_test  # noqa: E402

WORDS = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho".split()


def pairs(n, marker, seed=0):
    rng = random.Random(seed)
    texts, labels, groups = [], [], []
    for i in range(n):
        base = [rng.choice(WORDS) for _ in range(12)]
        a = " ".join(base)
        b = list(base)
        rng.shuffle(b)
        b = " ".join(b)
        if marker:
            b = b + " qqzz"  # a systematic "translationese" signature
        for text, lab in ((a, 0), (b, 1)):
            texts.append(text)
            labels.append(lab)
            groups.append(f"item{i}")
    return texts, labels, groups


def test_detects_systematic_signature():
    t, y, g = pairs(60, marker=True)
    res = translationese_test(t, y, g, n_perm=39, n_boot=200)
    assert res.auc > 0.95 and res.perm_p <= 0.05 and res.flagged
    assert any("qq" in f or "zz" in f for f, w in res.top_features[:15])


def test_no_signature_is_not_flagged():
    t, y, g = pairs(60, marker=False, seed=1)
    res = translationese_test(t, y, g, n_perm=19, n_boot=200)
    assert not res.flagged
    assert res.auc < 0.8


def test_rejects_single_class():
    with pytest.raises(ValueError):
        translationese_test(["a b", "c d"], [0, 0], ["1", "2"], n_perm=0)
