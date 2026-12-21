import json

from scdg.counterfactual import format_conllu
from scdg.counterfactual.build import main as build_main


def _make_corpus(tmp_path, lang, sents):
    src = tmp_path / "bible" / lang
    parsed = tmp_path / "conllu" / lang
    src.mkdir(parents=True)
    parsed.mkdir(parents=True)
    lines = {}
    for s in sents:
        lines.setdefault(int(s.meta["line"]), []).append(s.meta["text"])
    n = max(lines) + 1
    text = "\n".join(" ".join(lines.get(i, [])) for i in range(n)) + "\n"
    for split in ("train", "dev", "test"):
        (src / f"{split}.txt").write_text(text, encoding="utf-8")
        (parsed / f"{split}.conllu").write_text("".join(format_conllu(s) + "\n" for s in sents), encoding="utf-8")
        (src / f"{split}_ids.txt").write_text("".join(f"{split.upper()} {i}\n" for i in range(n)))
    return src, parsed, n


def test_build_writes_contract(tmp_path, eng, hin):
    for lang, sents in (("eng", eng), ("hin", hin)):
        src, parsed, n = _make_corpus(tmp_path, lang, sents)
        out_root = tmp_path / "out"
        assert build_main(["--lang", lang, "--src", str(src), "--parsed", str(parsed),
                           "--out-root", str(out_root)]) == 0
        ident = (out_root / f"{lang}-cf-identity" / "train.txt").read_text(encoding="utf-8")
        assert ident == (src / "train.txt").read_text(encoding="utf-8")
        for d in out_root.glob(f"{lang}-cf-*"):
            for split in ("train", "dev", "test"):  # dev: RQ4 selection and the dev-best checkpoint
                lines = (d / f"{split}.txt").read_text(encoding="utf-8").split("\n")
                assert len(lines) == n + 1 and lines[-1] == ""
                assert (d / f"{split}_ids.txt").read_text() == (src / f"{split}_ids.txt").read_text()
            stats = json.loads((d / "cf_stats.json").read_text())
            assert stats["splits"]["train"]["lines"] == n
            if d.name == "hin-cf-gender_remove":
                assert stats["gender_remove_audit"]["train"]["residual_feminine"] == 0
            if d.name.endswith("-identity"):
                assert stats["splits"]["train"]["lines_changed_vs_identity"] == 0


def test_build_joins_sentences_of_one_verse(tmp_path, eng):
    src, parsed, _ = _make_corpus(tmp_path, "eng", eng)
    out_root = tmp_path / "out"
    build_main(["--lang", "eng", "--src", str(src), "--parsed", str(parsed), "--out-root", str(out_root),
                "--variants", "sov"])
    line1 = (out_root / "eng-cf-sov" / "train.txt").read_text().split("\n")[1]
    assert line1 == "She the woman who came did not see. He good was."


def test_build_reads_shards(tmp_path, hin):
    src, parsed, _ = _make_corpus(tmp_path, "hin", hin)
    for split in ("train", "dev", "test"):
        f = parsed / f"{split}.conllu"
        f.rename(parsed / f"{split}.0-of-1.conllu")
    out_root = tmp_path / "out"
    build_main(["--lang", "hin", "--src", str(src), "--parsed", str(parsed), "--out-root", str(out_root),
                "--variants", "romanize"])
    first = (out_root / "hin-cf-romanize" / "train.txt").read_text(encoding="utf-8").split("\n")[0]
    assert first == "rājā nē śahara mēṁ ghara banāyā|"


def test_build_fails_on_lines_that_do_not_round_trip(tmp_path, hin):
    # hin-cf-romanize is registered lossless: a line its inverse cannot restore fails the build.
    import pytest

    src, parsed, _ = _make_corpus(tmp_path, "hin", hin)
    out_root = tmp_path / "out"
    args = ["--lang", "hin", "--src", str(src), "--parsed", str(parsed), "--out-root", str(out_root),
            "--variants", "romanize"]
    assert build_main(args) == 0
    stats = json.loads((out_root / "hin-cf-romanize" / "cf_stats.json").read_text())
    assert stats["splits"]["train"]["lines_not_round_tripping"] == 0
    for split in ("train", "dev", "test"):  # an ASCII ':' between a bare consonant and a vowel: k:a
        f = parsed / f"{split}.conllu"
        f.write_text(f.read_text(encoding="utf-8").replace("\tघर\t", "\tघर्:अ\t"), encoding="utf-8")
    with pytest.raises(ValueError, match="do not round-trip"):
        build_main(args)


def test_build_fails_on_fusion_collisions(tmp_path):
    # tur-cf-fusionalize must be injective: a fused type that also occurs unchanged ("evbiç" as a name) fails.
    import pytest

    from conftest import FIXTURES

    from scdg.counterfactual import read_conllu

    tur = list(read_conllu(FIXTURES / "tur.conllu"))
    src, parsed, _ = _make_corpus(tmp_path, "tur", tur)
    out_root = tmp_path / "out"
    args = ["--lang", "tur", "--src", str(src), "--parsed", str(parsed), "--out-root", str(out_root),
            "--variants", "fusionalize"]
    assert build_main(args) == 0
    stats = json.loads((out_root / "tur-cf-fusionalize" / "cf_stats.json").read_text())
    assert stats["fusion"]["dev"]["fused_types_also_unchanged"] == 0
    for split in ("train", "dev", "test"):
        f = parsed / f"{split}.conllu"
        f.write_text(f.read_text(encoding="utf-8").replace("\tAdam\tadam\t", "\tEvbiç\tevbiç\t"), encoding="utf-8")
    with pytest.raises(ValueError, match="not injective"):
        build_main(args)


def test_build_fails_on_duplicate_parse_across_shards(tmp_path, hin):
    # two shards that both parsed a boundary line would put its sentence twice into the verse
    import pytest

    src, parsed, _ = _make_corpus(tmp_path, "hin", hin)
    for split in ("train", "dev", "test"):
        f = parsed / f"{split}.conllu"
        text = f.read_text(encoding="utf-8")
        first = text.split("\n\n")[0] + "\n\n"
        (parsed / f"{split}.0-of-2.conllu").write_text(text, encoding="utf-8")
        (parsed / f"{split}.1-of-2.conllu").write_text(first, encoding="utf-8")
        f.unlink()
    with pytest.raises(ValueError, match="duplicate parse"):
        build_main(["--lang", "hin", "--src", str(src), "--parsed", str(parsed),
                    "--out-root", str(tmp_path / "out"), "--variants", "romanize"])


def test_bible_build_refuses_mixed_parser_versions(tmp_path, hin):
    import pytest

    from scdg.counterfactual.parse import file_sha256

    src, parsed, _ = _make_corpus(tmp_path, "hin", hin)
    for split in ("train", "dev", "test"):
        (parsed / f"{split}.conllu").rename(parsed / f"{split}.0-of-2.conllu")
        (parsed / f"{split}.1-of-2.conllu").write_text("", encoding="utf-8")
    for k, torch in ((0, "2.9.1"), (1, "2.16.0")):
        files = [{"src": str(src / f"{s}.txt"), "src_sha256": file_sha256(src / f"{s}.txt")}
                 for s in ("train", "dev", "test")]
        (parsed / f"parse_meta.{k}-of-2.json").write_text(json.dumps(
            {"stanza": "1.15.0", "torch": torch, "shard": f"{k}/2", "files": files}))
    args = ["--lang", "hin", "--src", str(src), "--parsed", str(parsed), "--out-root", str(tmp_path / "out"),
            "--variants", "romanize"]
    with pytest.raises(ValueError, match="mix torch"):
        build_main(args)
    meta = json.loads((parsed / "parse_meta.1-of-2.json").read_text())
    meta["torch"] = "2.9.1"
    (parsed / "parse_meta.1-of-2.json").write_text(json.dumps(meta))
    assert build_main(args) == 0


def test_build_fails_on_flexive_collisions(tmp_path, monkeypatch):
    # tur-cf-flexive is held to fusionalize's standard: round-trip errors and type collisions are fatal
    import pytest

    from conftest import FIXTURES

    from scdg.counterfactual import fusion as F
    from scdg.counterfactual import read_conllu

    tur = list(read_conllu(FIXTURES / "tur.conllu"))
    src, parsed, _ = _make_corpus(tmp_path, "tur", tur)
    out_root = tmp_path / "out"
    args = ["--lang", "tur", "--src", str(src), "--parsed", str(parsed), "--out-root", str(out_root),
            "--variants", "flexive"]
    assert build_main(args) == 0
    stats = json.loads((out_root / "tur-cf-flexive" / "cf_stats.json").read_text())
    for split in ("train", "dev", "test"):
        for k in ("roundtrip_errors", "output_types_with_several_sources", "fused_types_also_unchanged",
                  "stems_with_several_classes"):
            assert stats["flexive"][split][k] == 0
    with monkeypatch.context() as m:  # a round-trip error
        m.setattr(F, "defuse", lambda word, cls=0: word)
        with pytest.raises(ValueError, match="flexivize is not injective"):
            build_main(args)
    for split in ("train", "dev", "test"):  # "evbiç" (fused evden) also occurs unchanged, as a name
        f = parsed / f"{split}.conllu"
        f.write_text(f.read_text(encoding="utf-8").replace("\tAdam\tadam\t", "\tEvbiç\tevbiç\t"), encoding="utf-8")
    with pytest.raises(ValueError, match="flexivize is not injective"):
        build_main(args)


def test_bible_cache_is_keyed_on_the_counterfactual_code():
    # the cached bible(-cf) corpus is built by this code: changing it must change the cache key
    import yaml
    from conftest import ROOT

    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "train-matrix.yml").read_text())
    trigger = wf.get("on", wf.get(True))
    keys = trigger["workflow_dispatch"]["inputs"]["data_key_files"]["default"].split(",")
    assert {"data/bible/**", "src/scdg/counterfactual/**", "src/scdg/arabic_translit.py"} <= set(keys)
    for k in keys:
        assert list(ROOT.glob(k)), k
