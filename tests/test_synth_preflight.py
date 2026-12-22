"""scripts/launch/synth_preflight.py: alignment checks and the cross-language over-long drop."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("synth_preflight", ROOT / "scripts/launch/synth_preflight.py")
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)


def _corpus(root: Path, langs, long_doc=None, misalign=None):
    splits = {"train": [f"doc_{i:03d}" for i in range(40)], "dev": ["doc_900"], "test": ["doc_950", "doc_951"]}
    for l in langs:
        for sp, ids in splits.items():
            d = root / l
            d.mkdir(parents=True, exist_ok=True)
            texts = [f"{l} text {i} " * 5 for i in ids]
            if long_doc and l == long_doc[0] and long_doc[1] in ids:
                texts[ids.index(long_doc[1])] = "x" * 7000
            ids_w = list(reversed(ids)) if misalign == (l, sp) else ids
            (d / f"{sp}.txt").write_text("".join(t + "\n" for t in texts))
            (d / f"{sp}_ids.txt").write_text("".join(i + "\n" for i in ids_w))
    (root / "manifest.json").write_text(json.dumps({"languages": list(langs)}))


def test_drops_overlong_in_every_language(tmp_path, monkeypatch):
    langs = ["eng", "tur", "mya"]
    monkeypatch.setattr(pf, "expected_langs", lambda repo: langs)
    _corpus(tmp_path, langs, long_doc=("mya", "doc_950"))
    assert pf.main([str(tmp_path)]) == 0
    rep = json.loads((tmp_path / "preflight.json").read_text())
    assert list(rep["dropped"]) == ["doc_950"]
    for l in langs:
        assert (tmp_path / l / "test_ids.txt").read_text().split() == ["doc_951"]
        assert len((tmp_path / l / "test.txt").read_text().splitlines()) == 1


def test_check_only_and_misalignment_fail(tmp_path, monkeypatch):
    langs = ["eng", "tur"]
    monkeypatch.setattr(pf, "expected_langs", lambda repo: langs)
    _corpus(tmp_path / "a", langs, long_doc=("tur", "doc_003"))
    assert pf.main([str(tmp_path / "a"), "--check-only"]) == 1
    _corpus(tmp_path / "b", langs, misalign=("tur", "train"))
    assert pf.main([str(tmp_path / "b")]) == 1
    _corpus(tmp_path / "c", ["eng"])
    assert pf.main([str(tmp_path / "c")]) == 1   # tur missing
