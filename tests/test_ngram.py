import json
import math

import pytest

from scdg.ngram import CHAR_EOS, EOS, KneserNey, encode, run

TRAIN = [
    "In the beginning was the Word, and the Word was with God.",
    "The same was in the beginning with God.",
    "All things were made by him; and without him was not any thing made that was made.",
    "Привет, мир. Это проверка.",
] * 3


@pytest.mark.parametrize("order", [1, 3, 5])
def test_byte_distribution_sums_to_one(order):
    m = KneserNey(order).fit(TRAIN)
    for ctx in ["", encode("")[:1], encode("In the")[:-1], "\x00\x01\x02\x03"]:
        total = sum(m.prob(ctx, chr(i)) for i in range(EOS + 1))
        assert total == pytest.approx(1.0, abs=1e-9)


def test_char_distribution_sums_to_one():
    m = KneserNey(5, "char").fit(TRAIN)
    syms = sorted(m.charset) + [CHAR_EOS, "\u2603"]  # one unseen character stands for the escape slot
    for ctx in ["", encode("", "char")[:1], encode("In the", "char")[:-1]]:
        assert sum(m.prob(ctx, s) for s in syms) == pytest.approx(1.0, abs=1e-9)


def test_seen_text_is_cheaper_than_unseen_and_uniform():
    m = KneserNey(5).fit(TRAIN)
    seen, novel = m.verse_bits(TRAIN[0]), m.verse_bits("Zqx vbk jjw pqz.")
    assert 0 < seen < novel
    n = len(TRAIN[0].encode())
    assert seen < (n + 1) * math.log2(257)


def test_unseen_char_is_escaped():
    m = KneserNey(3, "char").fit(TRAIN)
    assert m.verse_bits("\u2603") > 8 * 3


def test_run_writes_trainer_format(tmp_path):
    data = tmp_path / "xx"
    data.mkdir()
    (data / "train.txt").write_text("\n".join(TRAIN) + "\n")
    (data / "dev.txt").write_text("And the Word was made flesh.\nПривет.\n")
    (data / "dev_ids.txt").write_text("JHN 1:14\nX 1:1\n")
    root = tmp_path / "results"
    out = root / "bible-ngram-dev" / "xx" / "byte" / "seed0"
    run(data, out, eval_split="dev")
    meta = json.loads((out / "meta.json").read_text())
    assert meta["total_steps"] == 1 and meta["eval_split"] == "dev"
    curve = [json.loads(l) for l in (out / "curve.jsonl").read_text().splitlines()]
    assert [r["step"] for r in curve] == [0, 1] and len(curve[-1]["verse_bits"]) == 2
    pytest.importorskip("pandas")  # the analysis loader needs the [analysis] extras
    from scdg.analysis.load import read_run

    r = read_run(out, root)
    assert r.item_ids == ["JHN 1:14", "X 1:1"]
    assert list(r.step) == [0, 1]
    assert r.final_bits.sum() == pytest.approx(r.total_bits[-1], rel=1e-3)
    assert r.total_bits[-1] < r.total_bits[0]


def test_script_refuses_test_split_without_tag(tmp_path, monkeypatch):
    import importlib.util
    import pathlib

    spec = importlib.util.spec_from_file_location(
        "ngram_baseline", pathlib.Path(__file__).parents[1] / "scripts" / "ngram_baseline.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "tag_exists", lambda tag=mod.PREREG_TAG: False)
    assert mod.main(["--root", str(tmp_path), "--split", "test"]) == 2
