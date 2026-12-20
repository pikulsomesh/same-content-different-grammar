import io
import json
import tarfile
import zipfile

from scdg.evaldata import belebele, flores, massive, multiblimp, xm3600
from scdg.evaldata.languages import DATASET_COLUMNS, covered, load_table, select


def test_language_table():
    t = load_table()
    assert len(t) == 50
    assert len({l.iso639_3 for l in t}) == 50
    # every language has at least one evaluation source or is explicitly noted as uncovered
    for l in t:
        assert any(l.codes[d] for d in DATASET_COLUMNS) or l.notes
    assert covered("massive")["cmn"] == "zh-CN"


def _add(tar, name, text):
    data = text.encode("utf-8")
    info = tarfile.TarInfo(name)
    info.size = len(data)
    tar.addfile(info, io.BytesIO(data))


def test_massive(tmp_path):
    tgz = tmp_path / "m.tgz"
    rows = [{"id": "2", "locale": "hi-IN", "partition": "test", "scenario": "alarm", "intent": "alarm_set",
             "utt": "सुबह पांच बजे", "annot_utt": "", "worker_id": "1"},
            {"id": "1", "locale": "hi-IN", "partition": "train", "scenario": "alarm", "intent": "alarm_query",
             "utt": "अलार्म", "annot_utt": "", "worker_id": "1"}]
    with tarfile.open(tgz, "w:gz") as tar:
        _add(tar, "1.1/data/hi-IN.jsonl", "\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    counts = massive.prepare(tmp_path / "raw", tmp_path / "out", select(["hin", "ipk"]), tar_path=tgz)
    assert counts == {"hin": 2}
    test = massive.load(tmp_path / "out", "hin")
    assert [r["id"] for r in test] == [2] and test[0]["intent"] == "alarm_set"
    assert json.loads((tmp_path / "out" / "manifest.json").read_text())["massive"]["counts"] == {"hin": 2}


def test_xm3600(tmp_path):
    zp = tmp_path / "captions.zip"
    lines = [{"image/key": "b", "en": {"caption": ["A dog.", "A brown dog."]}, "bn": {"caption": ["একটি কুকুর"]}},
             {"image/key": "a", "en": {"caption": ["Two cats."]}}]
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("captions.jsonl", "\n".join(json.dumps(x, ensure_ascii=False) for x in lines))
    counts = xm3600.prepare(tmp_path / "raw", tmp_path / "out", select(["eng", "ben"]), zip_path=zp)
    assert counts == {"eng": 2, "ben": 1}
    assert xm3600.load(tmp_path / "out", "eng")[1] == {"id": "b", "captions": ["A dog.", "A brown dog."]}


def test_multiblimp_tsv(tmp_path):
    p = tmp_path / "data.tsv"
    p.write_text("sen\twrong_sen\tphenomenon\tgrammatical_feature\tungrammatical_feature\n"
                 "She walks.\tShe walk.\tSV-#\tSing\tPlur\n"
                 '"Quoted" text runs.\t"Quoted" text run.\tSV-#\tSing\tPlur\n', encoding="utf-8")
    rows = multiblimp.read_tsv(p)
    assert rows[0]["good"] == "She walks." and rows[0]["feature"] == "Sing>Plur"
    assert len(rows) == 2


def test_belebele_normalise():
    r = belebele.normalise({"link": "u", "question_number": 2, "flores_passage": "P", "question": "Q",
                            "mc_answer1": "a", "mc_answer2": "b", "mc_answer3": "c", "mc_answer4": "d",
                            "correct_answer_num": "3"})
    assert r["answer"] == 2 and r["choices"] == ["a", "b", "c", "d"] and r["id"] == "u#2"


def test_flores200_fallback(tmp_path):
    tgz = tmp_path / "raw" / "flores_plus" / "flores200_dataset.tar.gz"
    tgz.parent.mkdir(parents=True)
    with tarfile.open(tgz, "w:gz") as tar:
        for split in ("dev", "devtest"):
            _add(tar, f"flores200_dataset/{split}/zho_Hans.{split}", "一。\n二。\n")
    counts = flores.prepare(tmp_path / "raw", tmp_path / "out", select(["cmn"]), source="flores200")
    assert counts == {"cmn": 4}
    assert [r["text"] for r in flores.load(tmp_path / "out", "cmn")] == ["一。", "二。"]
