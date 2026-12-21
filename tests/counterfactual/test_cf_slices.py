import csv
import json

import pytest

from scdg.counterfactual import format_conllu
from scdg.counterfactual.slices import H1B_VARIANTS, build, conllu_files


def _layout(tmp_path, eng, shards=1):
    """Fake UN layout: 4 verses as the 500MB slice (source lines 10..40), nested smaller slices."""
    by_line = {}
    for s in eng:
        by_line.setdefault(int(s.meta["line"]), []).append(s)
    lines = [by_line[i] for i in sorted(by_line)]          # 3 parsed lines
    texts = [" ".join(s.meta["text"] for s in group) for group in lines]
    src, ids, parsed = tmp_path / "un" / "en", tmp_path / "un" / "ids", tmp_path / "conllu"
    for d in (src, ids, parsed):
        d.mkdir(parents=True)
    split_src = {"train_500MB": [10, 20, 30], "train_50MB": [10, 20], "train_5MB": [20],
                 "valid": [41, 42, 43], "test": [51, 52, 53]}
    for split, srcl in split_src.items():
        with open(ids / f"{split}.tsv", "w") as f:
            f.write("source_line\tdoc_id\n" + "".join(f"{x}\tdoc{x // 10}\n" for x in srcl))
        idx = [ [10, 20, 30].index(x) for x in srcl] if split.startswith("train") else [0, 1, 2]
        (src / f"{split}.txt").write_text("".join(texts[i] + "\n" for i in idx), encoding="utf-8")
    for split in ("train_500MB", "valid", "test"):
        blocks = [format_conllu(s) + "\n" for group in lines for s in group]
        if shards == 1:
            (parsed / f"{split}.conllu").write_text("".join(blocks), encoding="utf-8")
        else:
            first = "".join(format_conllu(s) + "\n" for s in lines[0])
            rest = "".join(format_conllu(s) + "\n" for g in lines[1:] for s in g)
            (parsed / f"{split}.0-of-2.conllu").write_text(first, encoding="utf-8")
            (parsed / f"{split}.1-of-2.conllu").write_text(rest, encoding="utf-8")
    return src, ids, parsed, texts


@pytest.mark.parametrize(("shards", "jobs"), [(1, 1), (2, 1), (2, 2)])
def test_nested_slices_share_renderings(tmp_path, eng, shards, jobs):
    src, ids, parsed, texts = _layout(tmp_path, eng, shards)
    out = tmp_path / "out"
    stats = build(src, ids, parsed, out, handcheck_n=2, jobs=jobs)
    big = (out / "eng-cf-sov" / "train_500MB.txt").read_text().splitlines()
    assert (out / "eng-cf-sov" / "train_50MB.txt").read_text().splitlines() == big[:2]
    assert (out / "eng-cf-sov" / "train_5MB.txt").read_text().splitlines() == [big[1]]
    assert (out / "eng-cf-identity" / "train_500MB.txt").read_text().splitlines() == texts
    assert big[0] == "The king the old man a house in the city gave."
    chf = (out / "eng-cf-consistent_head_final" / "test.txt").read_text().splitlines()
    assert chf[0] == "The kingka the old manmu a houseri the city in gave."
    assert stats["sov"]["splits"]["train_5MB"] == {
        "lines": 1, "lines_missing_parse": 0, "lines_changed_vs_identity": 1, "share_changed": 1.0}
    assert set(stats) == set(H1B_VARIANTS)
    on_disk = json.loads((out / "eng-cf-sov" / "cf_stats.json").read_text())
    assert on_disk["splits"]["train_500MB"]["lines"] == 3


def test_handcheck_sample(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng)
    out = tmp_path / "out"
    build(src, ids, parsed, out, handcheck_n=2)
    with open(out / "eng-cf-handcheck" / "train_500MB.tsv") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert len(rows) == 2
    assert {"source", "identity", "sov", "consistent_head_final", "ok_sov", "notes"} <= set(rows[0])
    again = tmp_path / "again"
    build(src, ids, parsed, again, handcheck_n=2)
    assert (again / "eng-cf-handcheck" / "train_500MB.tsv").read_text() == \
        (out / "eng-cf-handcheck" / "train_500MB.tsv").read_text()


def test_rejects_non_nested_slice(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng)
    (ids / "train_5MB.tsv").write_text("source_line\tdoc_id\n99\tdoc9\n")
    with pytest.raises(ValueError, match="not nested"):
        build(src, ids, parsed, tmp_path / "out")


def test_incomplete_shards_fail(tmp_path, eng):
    _, _, parsed, _ = _layout(tmp_path, eng, shards=2)
    (parsed / "test.1-of-2.conllu").unlink()
    with pytest.raises(FileNotFoundError, match="incomplete"):
        conllu_files(parsed, "test")


def test_shards_sort_numerically(tmp_path):
    for k in (0, 2, 10, 1):
        (tmp_path / f"x.{k}-of-11.conllu").write_text("")
    with pytest.raises(FileNotFoundError):
        conllu_files(tmp_path, "x")  # 4 of 11 present
    for k in range(11):
        (tmp_path / f"x.{k}-of-11.conllu").write_text("")
    assert [p.name for p in conllu_files(tmp_path, "x")][9:] == ["x.9-of-11.conllu", "x.10-of-11.conllu"]


@pytest.mark.parametrize("jobs", [1, 2])
def test_shard_missing_a_line_fails(tmp_path, eng, jobs):
    # a shard that lost a line must not give an empty line in every variant
    src, ids, parsed, _ = _layout(tmp_path, eng, shards=2)
    f = parsed / "valid.1-of-2.conllu"
    blocks = [b for b in f.read_text(encoding="utf-8").split("\n\n") if b.strip()]
    f.write_text("".join(b + "\n\n" for b in blocks if "# line = 2\n" not in b), encoding="utf-8")
    with pytest.raises(ValueError, match="has no parse"):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0, jobs=jobs)


@pytest.mark.parametrize("jobs", [1, 2])
def test_shard_repeating_a_boundary_line_fails(tmp_path, eng, jobs):
    # shard 1 also parsed shard 0's last line: iter_lines must not write that sentence twice
    src, ids, parsed, _ = _layout(tmp_path, eng, shards=2)
    first = (parsed / "test.0-of-2.conllu").read_text(encoding="utf-8")
    second = parsed / "test.1-of-2.conllu"
    second.write_text(first + second.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate parse"):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0, jobs=jobs)


def test_parse_text_must_match_source(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng)
    f = src / "valid.txt"
    lines = f.read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1] + " Extra words."
    f.write_text("".join(x + "\n" for x in lines), encoding="utf-8")
    with pytest.raises(ValueError, match="does not match the source"):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0)


def test_empty_source_line_may_lack_a_parse(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng)
    f = parsed / "test.conllu"
    blocks = [b for b in f.read_text(encoding="utf-8").split("\n\n") if b.strip()]
    f.write_text("".join(b + "\n\n" for b in blocks if "# line = 2\n" not in b), encoding="utf-8")
    lines = (src / "test.txt").read_text(encoding="utf-8").splitlines()
    (src / "test.txt").write_text("".join(x + "\n" for x in lines[:2]) + "\n", encoding="utf-8")
    stats = build(src, ids, parsed, tmp_path / "out", handcheck_n=0)
    assert stats["identity"]["splits"]["test"]["lines_missing_parse"] == 1
    assert (tmp_path / "out" / "eng-cf-sov" / "test.txt").read_text().split("\n")[2] == ""


# ----- parse_meta: one parser version and one source text across shards ------------------------------
def _write_meta(parsed, src, shards, stanza="1.15.0", torch="2.9.1", sha=None):
    from scdg.counterfactual.parse import file_sha256

    for k in range(shards):
        files = [{"src": str(src / f"{s}.txt"), "src_sha256": sha or file_sha256(src / f"{s}.txt")}
                 for s in ("train_500MB", "valid", "test")]
        meta = {"lang": "eng", "stanza": stanza, "torch": torch, "git_commit": "abc", "shard": f"{k}/{shards}",
                "files": files}
        name = "parse_meta.json" if shards == 1 else f"parse_meta.{k}-of-{shards}.json"
        (parsed / name).write_text(json.dumps(meta))


def test_parse_meta_matching_shards_pass(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng, shards=2)
    _write_meta(parsed, src, 2)
    stats = build(src, ids, parsed, tmp_path / "out", handcheck_n=0)
    assert stats["sov"]["parser"]["torch"] == "2.9.1" and stats["sov"]["parser"]["stanza"] == "1.15.0"


@pytest.mark.parametrize("field,value,match", [("torch", "2.16.0", "mix torch"), ("stanza", "1.16.0", "mix stanza"),
                                               ("src_sha256", "0" * 64, "different source")])
def test_parse_meta_mixed_shards_fail(tmp_path, eng, field, value, match):
    src, ids, parsed, _ = _layout(tmp_path, eng, shards=2)
    _write_meta(parsed, src, 2)
    f = parsed / "parse_meta.1-of-2.json"
    meta = json.loads(f.read_text())
    if field == "src_sha256":
        meta["files"][1]["src_sha256"] = value
    else:
        meta[field] = value
    f.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match=match):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0)


def test_parse_meta_missing_for_a_shard_or_source_changed_fails(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng, shards=2)
    _write_meta(parsed, src, 2, sha="1" * 64)
    with pytest.raises(ValueError, match="not the file that was parsed"):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0)
    _write_meta(parsed, src, 2)
    (parsed / "parse_meta.0-of-2.json").unlink()
    with pytest.raises(ValueError, match="parse_meta missing"):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0)


def test_no_parse_meta_warns(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng)
    with pytest.warns(UserWarning, match="no parse_meta"):
        build(src, ids, parsed, tmp_path / "out", handcheck_n=0)


def test_parse_records_torch_commit_and_source_hash(tmp_path, monkeypatch):
    import sys
    import types

    from scdg.counterfactual import parse as P

    monkeypatch.setitem(sys.modules, "stanza", types.SimpleNamespace(__version__="1.15.0"))
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(__version__="2.9.1"))
    monkeypatch.setattr(P, "make_pipeline", lambda *a, **k: None)
    monkeypatch.setattr(P, "parse_lines", lambda nlp, lines, first_index=0: iter(()))
    src = tmp_path / "src"
    src.mkdir()
    (src / "valid.txt").write_text("a\nb\n")
    assert P.main(["--lang", "eng", "--src", str(src), "--out", str(tmp_path / "out"), "--splits", "valid",
                   "--shard", "1/2"]) == 0
    meta = json.loads((tmp_path / "out" / "parse_meta.1-of-2.json").read_text())
    assert meta["torch"] == "2.9.1" and meta["stanza"] == "1.15.0" and "git_commit" in meta
    assert meta["files"][0]["src_sha256"] == P.file_sha256(src / "valid.txt")


def test_hosted_build_header_lists_current_variants():
    from conftest import ROOT

    header = (ROOT / "data" / "un" / "build_un_hosted.sh").read_text().split("set -euo")[0]
    for name in H1B_VARIANTS:
        assert name in header, name


def test_parallel_render_matches_serial(tmp_path, eng):
    src, ids, parsed, _ = _layout(tmp_path, eng, shards=2)
    a = build(src, ids, parsed, tmp_path / "a", handcheck_n=3, jobs=1)
    b = build(src, ids, parsed, tmp_path / "b", handcheck_n=3, jobs=2)
    assert a == b
    for d in sorted((tmp_path / "a").rglob("*.t*")):
        assert (tmp_path / "b" / d.relative_to(tmp_path / "a")).read_bytes() == d.read_bytes()
