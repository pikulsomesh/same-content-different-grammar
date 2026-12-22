from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "launch"))
from plan import parse_langs, plan  # noqa: E402


def test_plan_skips_finished_runs(tmp_path: Path):
    res = tmp_path / "results"
    done = res / "bible" / "eng" / "bpe" / "seed0"
    done.mkdir(parents=True)
    (done / "verse_bits.tsv").write_text("verse_id\tbits\n")
    runs, skipped = plan("bible", ["eng", "hin"], ["bpe"], [0, 1], res, force=False)
    assert skipped == 1
    assert [(r["lang"], r["seed"]) for r in runs] == [("eng", 1), ("hin", 0), ("hin", 1)]
    assert runs[0]["out"] == "results/bible/eng/bpe/seed1"
    runs, skipped = plan("bible", ["eng"], ["bpe"], [0], res, force=True)
    assert len(runs) == 1 and skipped == 0


def test_parse_langs_from_csv(tmp_path: Path):
    f = tmp_path / "sel.csv"
    f.write_text("iso639_3,name\neng,English\nhin,Hindi\n")
    assert parse_langs(f"@{f}:iso639_3") == ["eng", "hin"]
    assert parse_langs("eng, hin,") == ["eng", "hin"]


def test_parse_langs_glob(tmp_path: Path, monkeypatch):
    for d in ("eng", "eng-cf-identity", "eng-cf-sov", "hin-cf-identity"):
        (tmp_path / "bible" / d).mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    assert parse_langs("@glob:bible/*-cf-*") == ["eng-cf-identity", "eng-cf-sov", "hin-cf-identity"]


def test_fetch_results_module_imports():
    import fetch_results

    assert "verse_bits.tsv" in fetch_results.KEEP


def test_scale_config_allows_truncation_bible_does_not():
    from scdg.config import load_config

    assert load_config("configs/scale.yaml").train.allow_truncation is True
    assert load_config("configs/bible.yaml").train.allow_truncation is False


def test_encode_docs_chunked_matches_single_batch():
    from scdg.data import encode_docs
    from scdg.tokenizers import ByteTokenizer

    tok = ByteTokenizer()
    texts = [f"line {i} ünïcode" * (i % 5 + 1) for i in range(1000)]
    a = encode_docs(tok, texts, chunk=7)
    b = encode_docs(tok, texts, chunk=10**6)
    assert len(a) == len(b) == len(texts)
    assert all((x == y).all() and x.dtype == y.dtype for x, y in zip(a, b))
    assert a[0][0] == tok.eos_id and a[0][-1] == tok.eos_id

def test_chain_payload_and_runs_filter(tmp_path):
    import chain
    import plan as plan_mod

    names = ["ckpt-un-500mb-eng-cf-xov-bpe-seed0", "un-500mb-eng-cf-xov-bpe-seed0", "ckpt-bible-hin-byte-seed2",
             "weights-un-500mb-eng-bpe-seed0"]
    assert chain.unfinished("un-500mb", names) == ["eng-cf-xov|bpe|0"]
    p = chain.payload({"arm": "un-500mb", "force": False, "chain_depth": "2", "resume_from_run": ""}, 123,
                      ["eng-cf-xov|bpe|0"])
    assert p["inputs"]["resume_from_run"] == "123" and p["inputs"]["chain_depth"] == "3"
    assert p["inputs"]["force"] == "false" and p["inputs"]["runs"] == "eng-cf-xov|bpe|0"
    runs, _ = plan_mod.plan("bible", ["hin", "eng"], ["bpe", "byte"], [0, 1, 2], tmp_path / "results", False)
    only = {("hin", "byte", "2")}
    kept = [r for r in runs if (r["lang"], r["tokenizer"], str(r["seed"])) in only]
    assert len(kept) == 1 and kept[0]["out"] == "results/bible/hin/byte/seed2"
