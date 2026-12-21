"""Tests for data/bible/prepare_bible.py on a tiny synthetic Bible."""

import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "data" / "bible" / "prepare_bible.py"
spec = importlib.util.spec_from_file_location("prepare_bible", SCRIPT)
pb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pb)

R = pb.RANGE
VREF = (
    ["GEN 1:1", "GEN 1:2"]
    + [f"MAT 1:{v}" for v in range(1, 6)]
    + [f"MRK 1:{v}" for v in range(1, 4)]
    + [f"ROM 1:{v}" for v in range(1, 4)]
    + ["2CO 13:12", "2CO 13:13"]
    + [f"1TI 1:{v}" for v in range(1, 3)]
)


def lines(**overrides):
    out = [f"text {ref}" for ref in VREF]
    for ref, val in overrides.items():
        out[VREF.index(ref.replace("_", " ", 1).replace("_", ":"))] = val
    return out


def test_range_merges_for_every_language_and_empty_verse_drops_unit():
    texts = {
        "aaa": lines(),
        "bbb": lines(MAT_1_3=R),  # bbb merged MAT 1:2-3
        "ccc": lines(MAT_1_5=""),  # ccc lacks MAT 1:5
    }
    units, report = pb.build_units(texts, VREF, pb.NT_BOOKS)
    verses = [u["verses"] for u in units]
    assert ["MAT 1:2", "MAT 1:3"] in verses
    assert not any("MAT 1:5" in v for v in verses)
    assert report["drops_involving_language"] == {"ccc": 1}
    merged = next(u for u in units if u["verses"] == ["MAT 1:2", "MAT 1:3"])
    assert merged["text"]["aaa"] == "text MAT 1:2 text MAT 1:3"
    assert merged["text"]["bbb"] == "text MAT 1:2"
    assert not any(v[0].startswith("GEN") for v in verses)  # NT scope only


def test_versification_group_always_merged():
    units, _ = pb.build_units({"aaa": lines(), "bbb": lines()}, VREF, pb.NT_BOOKS)
    assert ["2CO 13:12", "2CO 13:13"] in [u["verses"] for u in units]
    assert pb.unit_id(["2CO 13:12", "2CO 13:13"]) == "2CO 13:12-13"
    assert pb.unit_id(["REV 12:18", "REV 13:1"]) == "REV 12:18-13:1"


def test_range_never_merges_across_books():
    texts = {"aaa": lines(MRK_1_1=R)}
    units, report = pb.build_units(texts, VREF, pb.NT_BOOKS)
    assert report["dropped_units"] == 1  # orphan range at book start is dropped, not merged
    assert all(pb.book_of(u["verses"][0]) == pb.book_of(u["verses"][-1]) for u in units)


def test_bible_corpus_conversion():
    vref = ["MAT 17:20", "MAT 17:21", "MAT 17:22", "MRK 1:1", "MRK 1:2", "MRK 1:3",
            "2CO 13:12", "2CO 13:13"]
    xml = """<cesDoc><text><body>
      <div id="b.MAT"><seg id="b.MAT.17.20" type="verse">a</seg>
        <seg id="b.MAT.17.22" type="verse">c</seg></div>
      <div id="b.MAR"><seg id="b.MAR.1.1" type="verse">[Heading] x  y</seg></div>
      <div id="b.2CO"><seg id="b.2CO.13.12" type="verse">kiss</seg>
        <seg id="b.2CO.13.13" type="verse">saints</seg>
        <seg id="b.2CO.13.14" type="verse">grace</seg></div>
    </body></text></cesDoc>"""
    out = pb.bible_corpus_to_vref(xml, vref)
    assert out[0] == "a"
    assert out[1] == ""  # MAT 17:21 is a textual-variant verse: never read as a merge
    assert out[3] == "x y"  # MAR -> MRK, heading stripped, whitespace collapsed
    assert out[4] == R and out[5] == R  # short gap after text is read as merged verses
    assert out[6] == "kiss saints" and out[7] == "grace"  # KJV -> original versification


def run_pipeline(tmp_path, texts, test_books, dev_books):
    raw = tmp_path / "raw"
    (raw / "ebible").mkdir(parents=True)
    (raw / "aligned").mkdir()
    (raw / "ebible" / "vref.txt").write_text("\n".join(VREF) + "\n")
    sel = tmp_path / "selection.csv"
    with open(sel, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lang", "source", "file"])
        for lang, ls in texts.items():
            w.writerow([lang, "ebible", f"{lang}.txt"])
            (raw / "aligned" / f"{lang}.txt").write_text("\n".join(ls) + "\n")
    (tmp_path / "test.txt").write_text("\n".join(test_books) + "\n")
    (tmp_path / "dev.txt").write_text("# comment\n" + "\n".join(dev_books) + "\n")
    out = tmp_path / "out"
    pb.main(["align", "--selection", str(sel), "--raw", str(raw), "--out", str(out), "--extras", ""])
    pb.main(["split", "--out", str(out), "--test-books", str(tmp_path / "test.txt"),
             "--dev-books", str(tmp_path / "dev.txt")])
    return out


def test_split_is_identical_across_languages(tmp_path):
    texts = {"aaa": lines(), "bbb": lines(MAT_1_3=R), "ccc": lines(GEN_1_2="")}
    out = run_pipeline(tmp_path, texts, ["ROM"], ["1TI"])
    report = json.loads((out / "align_report.json").read_text())
    assert report["scope"] == "nt" and report["nt_only_languages"] == ["ccc"]
    ids = {s: (out / "aaa" / f"{s}_ids.txt").read_text() for s in ("train", "dev", "test")}
    assert ids["test"].split("\n")[:3] == ["ROM 1:1", "ROM 1:2", "ROM 1:3"]
    assert ids["dev"].split("\n")[:2] == ["1TI 1:1", "1TI 1:2"]
    assert "MRK 1:1" in ids["train"]
    for lang in texts:
        for s in ("train", "dev", "test"):
            assert (out / lang / f"{s}_ids.txt").read_text() == ids[s]
            n_lines = len((out / lang / f"{s}.txt").read_text().splitlines())
            assert n_lines == len(ids[s].splitlines())
    test_aaa = (out / "aaa" / "test.txt").read_text().splitlines()
    test_bbb = (out / "bbb" / "test.txt").read_text().splitlines()
    assert test_aaa == test_bbb == [f"text ROM 1:{v}" for v in range(1, 4)]


def test_overlapping_test_and_dev_books_fail(tmp_path):
    with pytest.raises(SystemExit):
        run_pipeline(tmp_path, {"aaa": lines()}, ["ROM"], ["ROM"])


def test_committed_selection_and_book_lists():
    rows = pb.read_selection(ROOT / "data" / "bible" / "selection.csv")
    assert len(rows) == 50
    assert {r["source"] for r in rows} <= {"ebible", "bible-corpus"}
    test = set(pb.read_test_books(ROOT / "data" / "bible" / "test_books.txt"))
    dev = set(pb.read_test_books(ROOT / "data" / "bible" / "dev_books.txt"))
    assert test == {"GAL", "EPH", "PHP", "COL", "1TH", "2TH", "JAS", "1PE"}  # prereg
    assert not test & dev
    assert (test | dev) <= set(pb.NT_BOOKS)
    assert "MRK" not in test | dev  # Mark is the hyperparameter-tuning book


def test_normalize_drops_invisible_layout_marks_keeps_zwnj():
    normalize = pb.normalize
    assert normalize("က\u200bခ \u200cپ\ufeff  x\u200e\u200f") == "ကခ \u200cپ x"
    assert normalize("می\u200cروم") == "می\u200cروم"  # Persian ZWNJ is orthographic


def test_extra_variant_follows_main_units_without_changing_them(tmp_path):
    texts = {"aaa": lines(MAT_1_3=R), "bbb": lines()}
    extra = lines(MAT_1_3="")  # same text as aaa, but the merge is left unmarked
    raw = tmp_path / "raw"
    out = run_pipeline(tmp_path, texts, ["ROM"], ["1TI"])
    (raw / "aligned" / "aaa-x.txt").write_text("\n".join(extra) + "\n")
    ex = tmp_path / "extras.csv"
    ex.write_text("lang,same_text_as,source,file\naaa-x,aaa,ebible,aaa-x.txt\n")
    before = (out / "units.tsv").read_text()
    common = ["--selection", str(tmp_path / "selection.csv"), "--raw", str(raw), "--out", str(out),
              "--extras", str(ex)]
    pb.main(["align", *common])
    pb.main(["split", *common, "--test-books", str(tmp_path / "test.txt"),
             "--dev-books", str(tmp_path / "dev.txt")])
    assert (out / "units.tsv").read_text() == before
    manifest = json.loads((out / "split_manifest.json").read_text())
    assert list(manifest["extras"]) == ["aaa-x"] and "aaa-x" not in manifest["languages"]
    for s in ("train", "dev", "test"):
        assert (out / "aaa-x" / f"{s}_ids.txt").read_text() == (out / "aaa" / f"{s}_ids.txt").read_text()
    assert (out / "aaa-x" / "train.txt").read_text() == (out / "aaa" / "train.txt").read_text()

    # Without the twin, the unmarked merge leaves a unit unfilled: that must fail loudly.
    ex.write_text("lang,same_text_as,source,file\naaa-x,,ebible,aaa-x.txt\n")
    with pytest.raises(SystemExit):
        pb.main(["align", *common])


def test_committed_extras_do_not_reuse_sample_codes():
    rows = pb.read_selection(ROOT / "data" / "bible" / "extras.csv")
    main = {r["lang"] for r in pb.read_selection(ROOT / "data" / "bible" / "selection.csv")}
    assert rows and all(r["lang"] not in main and r["same_text_as"] in main for r in rows)


def test_derived_extra_is_lossless_romanization_of_its_twin(tmp_path):
    from scdg.arabic_translit import deromanize

    # distinct verses (repeated text across chapters would be dropped as a duplicated chapter)
    ar = [("قَالَ: «سَلامٌ»،" if i % 2 else "مِنْ بُولُسَ.") + " سَلامٌ" * (i // 2) for i in range(len(VREF))]
    ar[VREF.index("MAT 1:3")] = R
    texts = {"arb": ar, "bbb": lines()}
    raw = tmp_path / "raw"
    out = run_pipeline(tmp_path, texts, ["ROM"], ["1TI"])
    ex = tmp_path / "extras.csv"
    ex.write_text("lang,same_text_as,source,file\narb-latn,arb,derived,translit:arabic-latin\n")
    common = ["--selection", str(tmp_path / "selection.csv"), "--raw", str(raw), "--out", str(out),
              "--extras", str(ex)]
    row = pb.read_selection(ex)[0]
    derived = pb.derive_lines(row, raw / "aligned")
    assert derived[VREF.index("MAT 1:3")] == R and derived[0] == "minᵒ buwlusa."
    (raw / "aligned" / "arb-latn.txt").write_text("\n".join(derived) + "\n", encoding="utf-8")
    pb.main(["align", *common])
    pb.main(["split", *common, "--test-books", str(tmp_path / "test.txt"),
             "--dev-books", str(tmp_path / "dev.txt")])
    for s in ("train", "dev", "test"):
        assert (out / "arb-latn" / f"{s}_ids.txt").read_text() == (out / "arb" / f"{s}_ids.txt").read_text()
        latin = (out / "arb-latn" / f"{s}.txt").read_text(encoding="utf-8")
        assert deromanize(latin) == (out / "arb" / f"{s}.txt").read_text(encoding="utf-8")

    ex.write_text("lang,same_text_as,source,file\narb-latn,arb,derived,translit:nope\n")
    with pytest.raises(SystemExit):
        pb.derive_lines(pb.read_selection(ex)[0], raw / "aligned")


def test_committed_extra_translations_are_open_second_translations():
    """G3 extras: <sample lang>__<translation id>, a different eBible text, open license, 8 languages."""
    sel = {r["lang"]: r for r in pb.read_selection(ROOT / "data" / "bible" / "selection.csv")}
    rows = pb.read_selection(ROOT / "data" / "bible" / "extra_translations.csv")
    assert len({r["base_lang"] for r in rows}) == 8
    for r in rows:
        base, _, tid = r["lang"].partition("__")
        assert base == r["base_lang"] in sel and tid == r["translation_id"], r["lang"]
        assert tid != sel[base]["translation_id"] and r["main_translation_id"] == sel[base]["translation_id"]
        assert r["source"] == "ebible" and r["file"] == f"{base}-{tid}.txt"
        assert "ND" not in r["license"] and "NC" not in r["license"], r["lang"]


def test_extras_accept_several_files_and_check_translation_codes(tmp_path):
    sel = tmp_path / "sel.csv"
    sel.write_text("lang,source,translation_id,file\naaa,ebible,a1,aaa-a1.txt\n")
    one, two = tmp_path / "one.csv", tmp_path / "two.csv"
    one.write_text("lang,source,translation_id,file\naaa-x,derived,a1,x\n")
    two.write_text("lang,source,translation_id,file\naaa__a2,ebible,a2,aaa-a2.txt\n")
    args = type("A", (), {"selection": str(sel), "extras": f"{one},{two}"})()
    assert [r["lang"] for r in pb.read_extras(args)] == ["aaa-x", "aaa__a2"]
    two.write_text("lang,source,translation_id,file\naaa__a3,ebible,a2,aaa-a2.txt\n")
    with pytest.raises(SystemExit):
        pb.read_extras(args)
    two.write_text("lang,source,translation_id,file\naaa-x,ebible,a2,aaa-a2.txt\n")
    with pytest.raises(SystemExit):
        pb.read_extras(args)
def _chapters_vref():
    return [f"ROM {c}:{v}" for c in (1, 2, 3) for v in range(1, 6)] + [f"EPH 1:{v}" for v in range(1, 4)]


def test_duplicated_chapter_is_dropped_in_every_language():
    vref = _chapters_vref()
    clean = [f"verse {r}" for r in vref]
    dup = list(clean)
    for v in range(1, 5):  # ROM 3:1-4 repeat ROM 2:1-4 (4/5 verses, like Zulu EPH 3 = EPH 2)
        dup[vref.index(f"ROM 3:{v}")] = clean[vref.index(f"ROM 2:{v}")]
    units, report = pb.build_units({"aaa": clean, "zzz": dup}, vref, pb.NT_BOOKS)
    kept = [u["verses"][0] for u in units]
    assert not any(r.startswith("ROM 3:") for r in kept)  # the copy goes, in every language
    assert sum(r.startswith("ROM 2:") for r in kept) == 5  # the original stays
    assert len(units) == len(vref) - 5
    assert report["duplicate_chapters"] == {"zzz": [{"chapter": "ROM 3", "copy_of": "ROM 2",
                                                     "identical_verses": 4, "verses": 5, "share": 0.8}]}
    assert report["duplicate_chapter_dropped_units"] == [f"ROM 3:{v}" for v in range(1, 6)]
    # a couple of shared verses (synoptic parallels) is not a duplicated chapter
    par = list(clean)
    par[vref.index("ROM 3:1")] = clean[vref.index("ROM 2:1")]
    par[vref.index("ROM 3:2")] = clean[vref.index("ROM 2:2")]
    units, report = pb.build_units({"aaa": clean, "zzz": par}, vref, pb.NT_BOOKS)
    assert len(units) == len(vref) and report["duplicate_chapters"] == {}


def test_epistle_subscriptions_stripped_for_por_and_tha_only():
    vref = ["ROM 16:26", "ROM 16:27", "GAL 6:17", "GAL 6:18", "PHP 4:23", "JAS 5:20"]
    por = ["Amém. Escrita no meio", "para todo o sempre! Amém! Escrita de Corinto aos Romanos, e enviada por Febe.",
           "x", "irmãos. Amém!Escrita de Roma para os Gálatas",
           "com todos vós. Amém! Para os filipenses. Escrita de Roma, enviada por Epafrodito",
           "pecados. Amém! Escrita"]
    out, changed = pb.strip_subscriptions("por", por, vref)
    assert changed == ["ROM 16:27", "GAL 6:18", "PHP 4:23"]
    assert out[1] == "para todo o sempre! Amém!" and out[3] == "irmãos. Amém!" and out[4] == "com todos vós. Amém!"
    assert out[0] == por[0] and out[5] == por[5]  # not a book-final epistle verse: untouched
    tha = ["ก [เขียน]", "เอเมน [เขียนถึงชาวโรมจากเมืองโครินธ์]", "x", "ท่าน [หมายเหตุ]", "เอเมน [เขียนถึงชาวฟีลิปปีจากกรุงโรม]", "y"]
    out, changed = pb.strip_subscriptions("tha", tha, vref)
    assert changed == ["ROM 16:27", "PHP 4:23"] and out[1] == "เอเมน" and out[4] == "เอเมน"
    assert out[3] == tha[3]  # a bracket that does not say "written" stays
    assert pb.strip_subscriptions("eng", por, vref) == (por, [])
