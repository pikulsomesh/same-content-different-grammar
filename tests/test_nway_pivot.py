"""Tests for data/nway/build_pivot_nway.py and its hand-off to the slicer."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


piv = load("build_pivot_nway", "data/nway/build_pivot_nway.py")
sl = load("prepare_un_slices", "data/un/prepare_un_slices.py")

# English sentence ids each pair contains (pairs overlap only partly, in different orders).
COVER = {
    "tr": list(range(0, 3000)),
    "fa": list(range(0, 3000, 2)),  # even ids only
    "hu": list(reversed(range(500, 3000))),
}


def make_pairs(root: Path):
    for lang, ids in COVER.items():
        pair = f"en-{lang}"
        d = root / pair
        d.mkdir(parents=True)
        en, ot, idl = [], [], []
        for n, i in enumerate(ids):
            en.append(f"English line {i} here.")
            ot.append(f"{lang} satır {i}")
            idl.append(f"en/2001/{i // 30}/1.xml.gz\t{lang}/2001/{i // 30}/9.xml.gz\t1\t1")
        # A duplicate English line with a different translation, and an empty other side.
        en.append("English line 600 here.")
        ot.append(f"{lang} OTHER 600")
        idl.append("en/2001/0/1.xml.gz\tx\t1\t1")
        en.append("English line 7 here.")
        ot.append("   ")
        idl.append("en/2001/0/1.xml.gz\tx\t1\t1")
        for suffix, rows in (("en", en), (lang, ot), ("ids", idl)):
            (d / f"OpenSubtitles.{pair}.{suffix}").write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_measure(tmp_path, capsys):
    make_pairs(tmp_path / "pairs")
    rep = piv.main(["--pairs", str(tmp_path / "pairs"), "--langs", "fa", "tr", "hu", "--measure"])
    # Intersection: even ids in 500..2999 -> 1250 rows.
    assert rep["rows_all"] == 1250
    assert rep["if_dropped"]["hu"]["rows"] == 1500
    assert rep["if_dropped"]["tr"]["rows"] == 1250


def test_build_and_slice(tmp_path):
    make_pairs(tmp_path / "pairs")
    out = tmp_path / "nway"
    piv.main(["--pairs", str(tmp_path / "pairs"), "--langs", "fa", "tr", "hu", "--out", str(out), "--name", "os"])
    files = {lang: (out / f"os.{lang}").read_text(encoding="utf-8").splitlines() for lang in ("en", "fa", "tr", "hu")}
    ids = (out / "os.ids").read_text(encoding="utf-8").splitlines()
    assert len({len(v) for v in files.values()} | {len(ids)}) == 1
    assert len(ids) == 1250
    for k, e in enumerate(files["en"]):
        i = int(e.split()[2])
        for lang in ("fa", "tr", "hu"):
            assert files[lang][k] == f"{lang} satır {i}"  # first translation kept, never "OTHER"
        assert ids[k].split()[0] == f"2001/{i // 30}"
    # Order follows the first pair (fa): ascending ids.
    assert [int(e.split()[2]) for e in files["en"]] == sorted(int(e.split()[2]) for e in files["en"])

    proc = tmp_path / "proc"
    sl.main(["--src", str(out), "--prefix", "os", "--langs", "en", "fa", "tr", "hu", "--out", str(proc),
             "--sizes", "5KB", "15KB", "--test-size", "2KB", "--valid-size", "1KB",
             "--source-name", "OpenSubtitles v2018 (test)", "--acknowledgement", "http://www.opensubtitles.org/"])
    man = json.loads((proc / "manifest.json").read_text(encoding="utf-8"))
    assert man["source"] == "OpenSubtitles v2018 (test)"
    for s in ("train_5KB", "train_15KB", "test"):
        n = {lang: man["splits"][s][lang]["lines"] for lang in ("en", "fa", "tr", "hu")}
        assert len(set(n.values())) == 1
    assert 0.99 * 15_000 <= man["splits"]["train_15KB"]["en"]["bytes"] <= 15_000


def test_stray_carriage_return_does_not_shift_rows(tmp_path):
    pairs = tmp_path / "pairs"
    make_pairs(pairs)
    for lang, k in (("en", 300), ("fa", 310)):  # rows inside the 4-way intersection
        f = pairs / "en-fa" / f"OpenSubtitles.en-fa.{lang}"
        rows = f.read_text(encoding="utf-8").split("\n")
        rows[k] = rows[k].replace(" ", " \r", 1)
        f.write_bytes("\n".join(rows).encode("utf-8"))
    out = tmp_path / "nway"
    piv.main(["--pairs", str(pairs), "--langs", "fa", "tr", "hu", "--out", str(out), "--name", "os"])
    en = (out / "os.en").read_text(encoding="utf-8").splitlines()
    fa = (out / "os.fa").read_text(encoding="utf-8").splitlines()
    assert len(en) == len(fa) == 1250
    for e, o in zip(en, fa):
        assert o == f"fa satır {int(e.split()[2])}"


def test_compressed_inputs_match_plain(tmp_path):
    """OPUS zips read in place, and gzipped slicer inputs, give the same output as plain files."""
    import gzip
    import shutil
    import zipfile

    plain = tmp_path / "plain"
    make_pairs(plain)
    zipped = tmp_path / "zipped"
    for d in plain.iterdir():
        (zipped / d.name).mkdir(parents=True)
        with zipfile.ZipFile(zipped / d.name / f"{d.name}.txt.zip", "w", zipfile.ZIP_DEFLATED) as zf:
            for f in d.iterdir():
                zf.write(f, f.name)
    args = ["--langs", "fa", "tr", "hu", "--name", "os"]
    piv.main(["--pairs", str(plain), "--out", str(tmp_path / "a"), *args])
    piv.main(["--pairs", str(zipped), "--out", str(tmp_path / "b"), *args])
    for lang in ("en", "fa", "tr", "hu", "ids"):
        assert (tmp_path / "a" / f"os.{lang}").read_bytes() == (tmp_path / "b" / f"os.{lang}").read_bytes()

    gz = tmp_path / "gz"
    gz.mkdir()
    for lang in ("en", "fa", "tr", "hu", "ids"):
        with open(tmp_path / "a" / f"os.{lang}", "rb") as src, gzip.open(gz / f"os.{lang}.gz", "wb") as dst:
            shutil.copyfileobj(src, dst)
    common = ["--prefix", "os", "--langs", "en", "fa", "tr", "hu", "--sizes", "5KB",
              "--test-size", "2KB", "--valid-size", "1KB"]
    sl.main(["--src", str(tmp_path / "a"), "--out", str(tmp_path / "pa"), *common])
    sl.main(["--src", str(gz), "--out", str(tmp_path / "pg"), *common])
    for lang in ("en", "fa", "tr", "hu"):
        for split in ("train_5KB", "valid", "test"):
            assert (tmp_path / "pa" / lang / f"{split}.txt").read_bytes() == (tmp_path / "pg" / lang / f"{split}.txt").read_bytes()
