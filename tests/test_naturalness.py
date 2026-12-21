import json
import math
import random

import pytest

torch = pytest.importorskip("torch")

from scdg.naturalness.goldfish import code_candidates, pick_model, study_languages  # noqa: E402
from scdg.naturalness.reference import length_matched_sample, segments  # noqa: E402
from scdg.naturalness.scoring import _windows, score_texts, score_token_ids  # noqa: E402
from scdg.naturalness.summary import summarize_scores  # noqa: E402

V = 260


class Markov:
    """Logits depend only on the current token, so scores must not depend on the window size."""

    def __init__(self, seed=0):
        g = torch.Generator().manual_seed(seed)
        self.table = torch.randn(V, V, generator=g)

    def __call__(self, ids, att):
        return self.table[ids]


class ByteScorer:
    bos_id, eos_id, pad_id, device = 256, 257, 0, "cpu"

    def __init__(self, max_len=512, fn=None):
        self.max_len = max_len
        self.fn = fn or (lambda ids, att: torch.zeros(*ids.shape, V))

    def encode(self, text):
        return list(text.encode("utf-8"))

    def logits(self, ids, att):
        return self.fn(ids, att)


def test_windows_cover_every_target_once():
    for n in [1, 5, 512, 513, 1000, 2049]:
        ws = _windows(n, 512, 256)
        scored = []
        for start, end, first in ws:
            assert end - start <= 512 and start <= first <= end
            scored.extend(range(first, end))
        assert scored == list(range(n))


def test_uniform_model_gives_log2_vocab_bits_per_token():
    s = ByteScorer()
    (res,) = score_texts(s, ["héllo wörld"])
    assert res.n_bytes == len("héllo wörld".encode()) == res.n_tokens
    assert res.bits == pytest.approx(res.n_tokens * math.log2(V), rel=1e-5)
    assert res.bits_per_byte == pytest.approx(math.log2(V), rel=1e-5)


def test_sliding_window_matches_full_context_for_markov_model():
    m = Markov()
    rng = random.Random(0)
    seqs = [[rng.randrange(256) for _ in range(L)] for L in (3, 40, 130, 301)]
    full = score_token_ids(m, seqs, bos_id=256, max_len=1024, stride=512)
    windowed = score_token_ids(m, seqs, bos_id=256, max_len=32, stride=8, batch_size=3)
    for (a, na), (b, nb) in zip(full, windowed):
        assert na == nb
        assert a == pytest.approx(b, rel=1e-5)


def test_batching_and_padding_do_not_change_scores():
    m = Markov(1)
    rng = random.Random(1)
    seqs = [[rng.randrange(256) for _ in range(rng.randrange(1, 50))] for _ in range(11)]
    one = [score_token_ids(m, [s], bos_id=256)[0] for s in seqs]
    many = score_token_ids(m, seqs, bos_id=256, batch_size=4, pad_id=5)
    for (a, _), (b, _) in zip(one, many):
        assert a == pytest.approx(b, rel=1e-5)


def test_eos_adds_one_prediction_and_empty_text_is_skipped():
    s = ByteScorer()
    a, b = score_texts(s, ["abc", ""])
    (c,) = score_texts(s, ["abc"], eos_id=257)
    assert c.n_tokens == a.n_tokens and c.bits == pytest.approx(a.bits + math.log2(V), rel=1e-5)
    assert b.n_bytes == 0 and math.isnan(b.bits_per_byte)
    assert summarize_scores([a, b])["n_texts"] == 1


def test_summary_gap_and_ratio():
    from scdg.naturalness.scoring import TextScore

    t = [TextScore(10, 10, 5, 30.0), TextScore(30, 30, 10, 60.0)]
    r = [TextScore(20, 20, 8, 40.0)]
    s = summarize_scores(t, r)
    assert s["bpb"] == pytest.approx(90 / 40)
    assert s["ref_bpb"] == pytest.approx(2.0)
    assert s["gap_bpb"] == pytest.approx(0.25)
    assert s["ratio_bpb"] == pytest.approx(1.125)


def test_goldfish_candidates_cover_every_study_language():
    langs = study_languages()
    assert len(langs) == 50
    for row in langs:
        c = code_candidates(row)
        assert c and all("_" in x and x == x.lower() for x in c)
    cmn = next(r for r in langs if r["lang"] == "cmn")
    assert code_candidates(cmn)[0] == "zho_hans"


def test_pick_model_prefers_largest_fixed_size_and_first_candidate():
    avail = {"zho_hans_100mb", "zho_hans_5mb", "zho_hans_full", "cmn_hans_1000mb"}
    assert pick_model(["zho_hans", "cmn_hans"], avail) == "goldfish-models/zho_hans_100mb"
    assert pick_model(["xxx_latn"], avail) is None


def test_length_matched_sample_follows_target_lengths():
    rng = random.Random(0)
    pool = ["x" * rng.randrange(5, 2000) for _ in range(5000)]
    target = [rng.randrange(80, 300) for _ in range(500)]
    out = length_matched_sample(target, pool, 400, seed=0)
    assert len(out) == 400
    lens = sorted(len(o) for o in out)
    assert 70 <= lens[len(lens) // 2] <= 320
    assert max(lens) <= 300 * 1.25


def test_segments_split_sentences_in_several_scripts():
    segs = list(segments("Erster Satz. Zweiter Satz! Dritter?\n\nयह वाक्य है। दूसरा वाक्य।\n第一句。第二句。"))
    assert "Erster Satz." in segs and "Zweiter Satz! Dritter?" in segs
    assert "यह वाक्य है।" in segs
    assert "第一句。" in segs


def test_collect_writes_table(tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "collect", Path(__file__).resolve().parents[1] / "scripts/naturalness/collect_naturalness.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for lang, gap in [("eng", 0.1), ("deu", 0.2)]:
        d = tmp_path / lang
        d.mkdir()
        (d / "summary.json").write_text(
            json.dumps({"lang": lang, "model_id": f"goldfish-models/{lang}_latn_1000mb",
                        "test": {"bpb": 1.0}, "all": {"bpb": 1.1, "ref_bpb": 1.0, "gap_bpb": gap, "n_texts": 3}})
        )
    assert mod.main([str(tmp_path)]) == 0
    text = (tmp_path / "naturalness.csv").read_text()
    assert text.splitlines()[0].startswith("lang,model_id,bpb")
    assert "deu" in text and "0.2" in text


def test_eval_text_normalized_like_training_text():
    import importlib.util
    from pathlib import Path

    from scdg.evaldata.common import nfc

    spec = importlib.util.spec_from_file_location(
        "prepare_bible", Path(__file__).resolve().parents[1] / "data" / "bible" / "prepare_bible.py")
    pb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pb)
    for s in ["မ\u200bင်\u200f", "\ufeffשלום\u200e  עולם ", "e\u0301 \t x", "क्\u200dष"]:
        assert nfc(s) == pb.normalize(s), s


def test_naturalness_refuses_test_books_before_freeze(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path

    p = Path(__file__).resolve().parents[1] / "scripts" / "naturalness" / "score_naturalness.py"
    spec = importlib.util.spec_from_file_location("score_naturalness", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "tag_exists", lambda tag="prereg-v1": False)
    d = tmp_path / "data" / "eng"
    d.mkdir(parents=True)
    (d / "test.txt").write_text("a\n")
    rc = mod.main(["--lang", "eng", "--data-dir", str(tmp_path / "data"), "--out", str(tmp_path / "o"),
                   "--model", "x", "--reference", "none"])
    assert rc == 2
