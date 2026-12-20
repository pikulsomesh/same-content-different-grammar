import math

import pytest

from scdg.evaldata import contamination, scoring
from scdg.evaldata.baselines import ByteUnigramScorer


def byte_lm(vocab=256):
    """A uniform model over bytes: every token costs log2(vocab) bits."""
    enc = lambda s: list(s.encode("utf-8"))  # noqa: E731
    lp = lambda ids: [-math.log(vocab)] * (len(ids) - 1)  # noqa: E731
    return enc, lp


@pytest.mark.parametrize("max_len", [None, 4, 7, 100])
def test_causal_scorer_counts_only_target_tokens(max_len):
    enc, lp = byte_lm()
    s = scoring.CausalLMScorer(enc, lp, bos_id=0, max_len=max_len)
    bits = s.surprisal_bits(["hello", "héllo"], ["some context", None])
    assert bits == pytest.approx([5 * 8.0, 6 * 8.0])


def test_minimal_pairs_and_mc():
    sc = ByteUnigramScorer(["aaaa"])  # 'a' is cheap, everything else is expensive
    res = scoring.minimal_pairs(sc, [{"good": "aa", "bad": "ab", "phenomenon": "x"},
                                     {"good": "bb", "bad": "aa", "phenomenon": "y"}])
    assert res["acc"] == 0.5 and res["by_phenomenon"]["x"]["acc"] == 1.0
    mc = scoring.multiple_choice(sc, [{"passage": "p", "question": "q", "choices": ["zz", "a", "zzz", "q"],
                                       "answer": 1}])
    assert mc["acc"] == 1.0 and mc["acc_per_byte"] == 1.0


def test_caption_surprisal_averages_within_image():
    sc = ByteUnigramScorer([""])  # uniform: 8 bits per byte
    res = scoring.caption_surprisal(sc, [{"id": "i", "captions": ["ab", "abcd"]}, {"id": "j", "captions": ["a"]}])
    assert res["per_item"] == {"i": 24.0, "j": 8.0}
    assert res["total_bits"] == 32.0 and res["n_captions"] == 3


def test_parallel_surprisal():
    sc = ByteUnigramScorer([""])
    res = scoring.parallel_surprisal(sc, [{"id": 1, "text": "ab"}, {"id": 2, "text": "é"}])
    assert res["total_bits"] == 32.0 and res["bits_per_byte"] == 8.0


def test_nearest_centroid():
    feats = {"wake me": [1, 0], "alarm": [0.9, 0.1], "rain?": [0, 1], "weather": [0.1, 1]}
    f = lambda texts: [feats[t] for t in texts]  # noqa: E731
    train = [{"text": "wake me", "intent": "alarm"}, {"text": "rain?", "intent": "weather"}]
    test = [{"text": "alarm", "intent": "alarm"}, {"text": "weather", "intent": "weather"}]
    assert scoring.nearest_centroid_intent(f, train, test)["acc"] == 1.0


def test_contamination():
    ev = ["one two three four five", "x y z"]
    r = contamination.overlap(["blah one two three four five blah"], ev, n=5)
    assert r["ids"] == [0]
    r = contamination.overlap(["今日は良い天気です"], ["良い天気"], chars=True, n=4)
    assert r["n_contaminated"] == 1
