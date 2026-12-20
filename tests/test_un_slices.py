"""Tests for data/un/prepare_un_slices.py on a small synthetic six-way corpus."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "data" / "un" / "prepare_un_slices.py"
spec = importlib.util.spec_from_file_location("prepare_un_slices", SCRIPT)
pus = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pus)

LANGS = pus.LANGS
# Per-language "translation" of row i; Chinese is shorter in characters, Arabic/Russian are 2-byte scripts.
TEMPLATES = {
    "ar": "جملة رقم {i} من الوثيقة {d}",
    "en": "Sentence number {i} of document {d}.",
    "es": "Frase número {i} del documento {d}.",
    "fr": "Phrase numéro {i} du document {d}.",
    "ru": "Предложение номер {i} документа {d}.",
    "zh": "文件{d}第{i}句。",
}


def make_corpus(root: Path, n_docs=200, lines_per_doc=20, with_ids=True):
    src = root / "6way"
    src.mkdir(parents=True)
    rows = {lang: [] for lang in LANGS}
    ids = []
    for d in range(n_docs):
        for j in range(lines_per_doc):
            i = d * lines_per_doc + j
            for lang in LANGS:
                rows[lang].append(TEMPLATES[lang].format(i=i, d=d))
            ids.append(f"doc/{d:04d}.xml 1:1 {j}")
    # Boilerplate duplicate, an empty side, and stray whitespace.
    for lang in LANGS:
        rows[lang][5] = "Agenda item 3"
        rows[lang][45] = "Agenda item 3"
    rows["fr"][7] = "   "
    rows["en"][9] = "  Sentence   number 9 of document 0.  "
    for lang in LANGS:
        (src / f"UNv1.0.6way.{lang}").write_text("\n".join(rows[lang]) + "\n", encoding="utf-8")
    if with_ids:
        (src / "UNv1.0.6way.ids").write_text("\n".join(ids) + "\n", encoding="utf-8")
    return src


def run(tmp_path, **kw):
    src = make_corpus(tmp_path, with_ids=kw.pop("with_ids", True))
    out = tmp_path / "out"
    argv = ["--src", str(src), "--out", str(out),
            "--sizes", "20KB", "50KB", "100KB", "--test-size", "5KB", "--valid-size", "3KB"]
    for k, v in kw.items():
        argv += [f"--{k.replace('_', '-')}", str(v)]
    pus.main(argv)
    return out, json.loads((out / "manifest.json").read_text(encoding="utf-8"))


def read(out, lang, split):
    return (out / lang / f"{split}.txt").read_text(encoding="utf-8").splitlines()


def ids(out, split):
    lines = (out / "ids" / f"{split}.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return [tuple(x.split("\t")) for x in lines]


def test_alignment_and_sizes(tmp_path):
    out, man = run(tmp_path)
    splits = ["test", "valid", "train_20KB", "train_50KB", "train_100KB"]
    for s in splits:
        n = {lang: len(read(out, lang, s)) for lang in LANGS}
        assert len(set(n.values())) == 1, (s, n)
        assert len(ids(out, s)) == n["en"]
        # Same source rows in every language: the row number is recoverable from every side.
        for (src_line, _), en, zh in zip(ids(out, s), read(out, "en", s), read(out, "zh", s)):
            if "Agenda" not in en:
                assert f"number {src_line} " in en and f"第{src_line}句" in zh
    for s, target in (("train_20KB", 20_000), ("train_50KB", 50_000), ("train_100KB", 100_000)):
        b = man["splits"][s]["en"]["bytes"]
        assert target * 0.99 <= b <= target
        assert (out / "en" / f"{s}.txt").stat().st_size == b


def test_nested_and_disjoint(tmp_path):
    out, _ = run(tmp_path)
    small, mid, big = (set(ids(out, s)) for s in ("train_20KB", "train_50KB", "train_100KB"))
    assert small <= mid <= big
    held = set(ids(out, "test")) | set(ids(out, "valid"))
    assert not held & big
    # Held-out splits are whole documents that never appear in training.
    held_docs = {d for _, d in held}
    assert not held_docs & {d for _, d in big}


def test_filters(tmp_path):
    out, man = run(tmp_path)
    c = man["filter_counts"]
    assert c["duplicate"] == 1 and c["empty"] == 1
    every = set()
    for s in ("test", "valid", "train_100KB"):
        every |= {int(i) for i, _ in ids(out, s)}
    assert 7 not in every  # empty French side drops the whole row
    assert 45 not in every  # second copy of the boilerplate line
    all_en = sum((read(out, "en", s) for s in ("test", "valid", "train_100KB")), [])
    assert "Sentence number 9 of document 0." in all_en


def test_deterministic(tmp_path):
    a, man_a = run(tmp_path / "a")
    b, man_b = run(tmp_path / "b", seed=20261220)
    for s in man_a["splits"]:
        assert man_a["splits"][s]["zh"]["sha256"] == man_b["splits"][s]["zh"]["sha256"]
    c, man_c = run(tmp_path / "c", seed=1)
    assert man_a["splits"]["test"]["en"]["sha256"] != man_c["splits"]["test"]["en"]["sha256"]


def test_without_ids_file(tmp_path):
    out, man = run(tmp_path, with_ids=False)
    assert man["ids_file"] is None
    assert ids(out, "test")[0][1].startswith("block")


def test_too_small_corpus_fails(tmp_path):
    src = make_corpus(tmp_path)
    with pytest.raises(SystemExit):
        pus.main(["--src", str(src), "--out", str(tmp_path / "o"), "--sizes", "10MB"])


def test_parse_size():
    assert pus.parse_size("5MB") == 5_000_000
    assert pus.parse_size("500kb") == 500_000
    assert pus.size_label(50_000_000) == "50MB"


def _splits(out, lang):
    names = ["test", "valid", "train_100KB"]
    return {s: (out / lang / f"{s}.txt").read_text(encoding="utf-8").splitlines() for s in names}


def test_non_consecutive_document_stays_whole(tmp_path):
    src = make_corpus(tmp_path)
    ids = (src / "UNv1.0.6way.ids").read_text(encoding="utf-8").splitlines()
    # interleave documents 0 and 1 line by line (A B A B ...)
    a, b = ids[:20], ids[20:40]
    ids[:40] = [x for pair in zip(a, b) for x in pair]
    (src / "UNv1.0.6way.ids").write_text("\n".join(ids) + "\n", encoding="utf-8")
    out = tmp_path / "out"
    pus.main(["--src", str(src), "--out", str(out), "--sizes", "20KB", "50KB", "100KB",
              "--test-size", "5KB", "--valid-size", "3KB"])
    docs = {}
    for s in ("test", "valid", "train_100KB"):
        for line in (out / "ids" / f"{s}.tsv").read_text(encoding="utf-8").splitlines()[1:]:
            docs.setdefault(line.split("\t")[1], set()).add("train" if s.startswith("train") else s)
    assert all(len(v) == 1 for v in docs.values())
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert man["documents"] == 200


def test_shared_translation_cannot_leak_from_test_into_train(tmp_path):
    src = make_corpus(tmp_path)
    rows = {lang: (src / f"UNv1.0.6way.{lang}").read_text(encoding="utf-8").splitlines() for lang in LANGS}
    # every document's line 3 has a distinct English side but the same French side
    for d in range(200):
        rows["fr"][d * 20 + 3] = "Oui !"
        rows["fr"][d * 20 + 4] = "oui."  # same once case and punctuation are ignored
    for lang in LANGS:
        (src / f"UNv1.0.6way.{lang}").write_text("\n".join(rows[lang]) + "\n", encoding="utf-8")
    out = tmp_path / "out"
    pus.main(["--src", str(src), "--out", str(out), "--sizes", "20KB", "50KB", "100KB",
              "--test-size", "5KB", "--valid-size", "3KB"])
    for li, lang in enumerate(LANGS):
        sp = _splits(out, lang)
        held = {pus.overlap_key(li, t) for t in sp["test"] + sp["valid"]}
        assert not held & {pus.overlap_key(li, t) for t in sp["train_100KB"]}, lang
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert man["filter_counts"]["heldout_overlap"] > 0
    n = {lang: len(_splits(out, lang)["train_100KB"]) for lang in LANGS}
    assert len(set(n.values())) == 1  # rows dropped whole, still aligned
