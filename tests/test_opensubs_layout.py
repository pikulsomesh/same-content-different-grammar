"""OpenSubtitles scale set: OPUS pairs -> N-way corpus -> slices -> per-arm trainer directories.

Covers data/nway/build_pivot_nway.py, data/un/prepare_un_slices.py (with the PR 15 held-out
overlap filter) and data/nway/layout_arms.py together, on a small synthetic 4-language corpus.
"""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


piv = load("build_pivot_nway", "data/nway/build_pivot_nway.py")
sl = load("prepare_un_slices", "data/un/prepare_un_slices.py")
lay = load("layout_arms", "data/nway/layout_arms.py")

LANGS = ("fa", "tr", "zh_cn")
N = 3000  # English sentence ids 0..N-1, 30 per movie


def make_pairs(root: Path):
    """Every pair holds all N sentences. Translations collide across English lines the way short
    subtitle lines do: in Turkish, sentences i and i+1000 share one translation for i % 7 == 0."""
    for lang in LANGS:
        pair = f"en-{lang}"
        d = root / pair
        d.mkdir(parents=True)
        en, ot, idl = [], [], []
        for i in range(N):
            en.append(f"Subtitle line {i}, movie {i // 30}.")
            j = i - 1000 if (lang == "tr" and i >= 1000 and (i - 1000) % 7 == 0) else i
            ot.append({"fa": f"خط {j} فیلم", "tr": f"Altyazı {j}!", "zh_cn": f"字幕{j}。"}[lang])
            idl.append(f"en/1999/{i // 30}/1.xml.gz\t{lang}/1999/{i // 30}/2.xml.gz\t1\t1")
        for suffix, rows in (("en", en), (lang, ot), ("ids", idl)):
            (d / f"OpenSubtitles.{pair}.{suffix}").write_text("\n".join(rows) + "\n", encoding="utf-8")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("os")
    make_pairs(tmp / "pairs")
    piv.main(["--pairs", str(tmp / "pairs"), "--langs", *LANGS, "--out", str(tmp / "nway"), "--name", "os"])
    sl.main(["--src", str(tmp / "nway"), "--prefix", "os", "--langs", "en", *LANGS, "--out", str(tmp / "slices"),
             "--sizes", "20KB", "60KB", "--test-size", "6KB", "--valid-size", "3KB"])
    lay.main(["--slices", str(tmp / "slices"), "--out", str(tmp / "arms"),
              "--arm", "os-5mb=train_20KB", "--arm", "os-smax=train_60KB"])
    return tmp


def lines(p: Path):
    return p.read_text(encoding="utf-8").splitlines()


def test_arm_directories_and_language_codes(built):
    for arm in ("os-5mb", "os-smax"):
        langs = sorted(p.name for p in (built / "arms" / arm).iterdir())
        assert langs == ["cmn", "eng", "pes", "tur"]
        for lang in langs:
            d = built / "arms" / arm / lang
            for f in ("train.txt", "test.txt", "test_ids.txt", "dev.txt", "dev_ids.txt"):
                assert (d / f).is_file(), (arm, lang, f)
    layout = json.loads((built / "arms" / "layout.json").read_text(encoding="utf-8"))
    assert layout["arms"] == {"os-5mb": "train_20KB", "os-smax": "train_60KB"}
    assert layout["languages"]["zh_cn"] == "cmn"
    assert all(v == 0 for v in layout["checks"]["heldout_leaks"].values())


def test_heldout_sets_are_parallel_and_shared_across_arms(built):
    a = built / "arms"
    ref_ids = lines(a / "os-5mb" / "eng" / "test_ids.txt")
    assert len(ref_ids) > 50
    for arm in ("os-5mb", "os-smax"):
        for lang in ("eng", "pes", "tur", "cmn"):
            d = a / arm / lang
            assert lines(d / "test_ids.txt") == ref_ids
            assert lines(d / "test.txt") == lines(a / "os-5mb" / lang / "test.txt")
            assert len(lines(d / "dev.txt")) == len(lines(d / "dev_ids.txt"))
    # Line k is the same sentence in every language: the source row is recoverable from every side.
    for i, (e, z, p) in enumerate(zip(*(lines(a / "os-5mb" / x / "test.txt") for x in ("eng", "cmn", "pes")))):
        k = int(e.split()[2].rstrip(","))
        assert z == f"字幕{k}。" and p == f"خط {k} فیلم"
        assert ref_ids[i].startswith(f"1999/{k // 30}#")


def test_train_and_heldout_are_disjoint(built):
    a = built / "arms"
    held_docs = {x.split("#")[0] for f in ("test_ids.txt", "dev_ids.txt") for x in lines(a / "os-smax" / "eng" / f)}
    ids = sl_ids(built, "train_60KB")
    assert not {doc for _, doc in ids} & held_docs
    for lang in ("eng", "pes", "tur", "cmn"):
        held = set(lines(a / "os-smax" / lang / "test.txt")) | set(lines(a / "os-smax" / lang / "dev.txt"))
        assert not held & set(lines(a / "os-smax" / lang / "train.txt")), lang


def test_shared_translation_is_kept_out_of_training(built):
    """Turkish gives sentences i and i+1000 one translation; whichever is held out, the other must not
    be trained on in any language (the PR 15 leak fix), or Turkish alone would see test text."""
    a = built / "arms"
    held_tr = set(lines(a / "os-smax" / "tur" / "test.txt")) | set(lines(a / "os-smax" / "tur" / "dev.txt"))
    shared = [t for t in held_tr if int(t.split()[1].rstrip("!")) % 7 == 0]
    assert shared, "fixture should put some shared translations in the held-out sets"
    man = json.loads((built / "slices" / "manifest.json").read_text(encoding="utf-8"))
    assert man["filter_counts"]["heldout_overlap"] > 0
    train_tr = set(lines(a / "os-smax" / "tur" / "train.txt"))
    assert not train_tr & held_tr


def test_slices_nested_and_sized(built):
    a = built / "arms"
    for lang in ("eng", "tur"):
        small, large = lines(a / "os-5mb" / lang / "train.txt"), lines(a / "os-smax" / lang / "train.txt")
        assert set(small) <= set(large) and len(large) > 2 * len(small)
    en_bytes = (a / "os-smax" / "eng" / "train.txt").stat().st_size
    assert 0.99 * 60_000 <= en_bytes <= 60_000


def test_trainer_reads_the_layout(built):
    data = pytest.importorskip("scdg.data")
    for split in ("train", "test", "dev"):
        s = data.load_split(built / "arms" / "os-5mb" / "tur", split)
        assert s.texts and len(s.ids) == len(s.texts)


def test_refuses_leaky_slices(built, tmp_path):
    """Hand-corrupt a copy of the slices: a held-out line put into training must stop the layout."""
    import shutil

    bad = tmp_path / "slices"
    shutil.copytree(built / "slices", bad)
    test_line = lines(bad / "zh_cn" / "test.txt")[0]
    train = lines(bad / "zh_cn" / "train_60KB.txt")
    train[-1] = test_line.replace("。", " !")  # same line after case folding and punctuation removal
    (bad / "zh_cn" / "train_60KB.txt").write_text("\n".join(train) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="match held-out"):
        lay.main(["--slices", str(bad), "--out", str(tmp_path / "arms"), "--arm", "os-smax=train_60KB"])


def test_refuses_unparallel_heldout(built, tmp_path):
    import shutil

    bad = tmp_path / "slices"
    shutil.copytree(built / "slices", bad)
    rows = lines(bad / "tr" / "test.txt")
    (bad / "tr" / "test.txt").write_text("\n".join(rows[:-1]) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="not parallel"):
        lay.main(["--slices", str(bad), "--out", str(tmp_path / "arms"), "--arm", "os-smax=train_60KB"])


def sl_ids(built, split):
    return lay.read_ids(built / "slices" / "ids" / f"{split}.tsv")


def test_opensubtitles_weights_are_never_exported():
    wa = load("weights_allowed", "scripts/launch/weights_allowed.py")
    for lang in ("eng", "fra", "cmn"):
        assert wa.allowed(lang, "os-5mb") is False
        assert wa.allowed(lang, "os-smax") is False


def _with_variants(built, tmp_path):
    """Copy the slices and add counterfactual variant dirs the way scdg.counterfactual.slices writes them."""
    import shutil

    sl_dir = tmp_path / "slices"
    shutil.copytree(built / "slices", sl_dir)
    for v in ("eng-cf-identity", "eng-cf-sov", "eng-cf-handcheck"):
        (sl_dir / v).mkdir()
        for split in ("test", "valid", "train_20KB", "train_60KB"):
            rows = lines(sl_dir / "en" / f"{split}.txt")
            if v == "eng-cf-sov":
                rows = [" ".join(reversed(r.split())) for r in rows]
            (sl_dir / v / f"{split}.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return sl_dir


def test_counterfactual_variants_are_laid_out_with_shared_ids(built, tmp_path):
    sl_dir = _with_variants(built, tmp_path)
    out = tmp_path / "arms"
    lay.main(["--slices", str(sl_dir), "--out", str(out), "--arm", "un-5mb=train_20KB", "--arm", "un-50mb=train_60KB"])
    names = sorted(p.name for p in (out / "un-5mb").iterdir())
    assert names == ["cmn", "eng", "eng-cf-identity", "eng-cf-sov", "pes", "tur"]  # handcheck excluded
    for arm, split in (("un-5mb", "train_20KB"), ("un-50mb", "train_60KB")):
        v = out / arm / "eng-cf-sov"
        assert lines(v / "test_ids.txt") == lines(out / arm / "eng" / "test_ids.txt")
        assert lines(v / "train.txt") == lines(sl_dir / "eng-cf-sov" / f"{split}.txt")
    layout = json.loads((out / "layout.json").read_text(encoding="utf-8"))
    assert layout["variants"] == ["eng-cf-identity", "eng-cf-sov"]
    assert set(layout["checks"]["heldout_leaks"]) >= {"eng-cf-sov", "eng-cf-identity"}


def test_variant_with_missing_line_is_refused(built, tmp_path):
    sl_dir = _with_variants(built, tmp_path)
    rows = lines(sl_dir / "eng-cf-sov" / "train_60KB.txt")
    (sl_dir / "eng-cf-sov" / "train_60KB.txt").write_text("\n".join(rows[1:]) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="not parallel"):
        lay.main(["--slices", str(sl_dir), "--out", str(tmp_path / "arms"), "--arm", "un-50mb=train_60KB"])


def test_un_six_way_layout(tmp_path):
    """The UN slicer's output (codes ar en es fr ru zh, pseudo-free real ids) lays out under ISO codes."""
    tun = load("test_un_slices", "tests/test_un_slices.py")
    src = tun.make_corpus(tmp_path)
    out = tmp_path / "un"
    tun.pus.main(["--src", str(src), "--out", str(out), "--sizes", "20KB", "50KB", "100KB",
                  "--test-size", "5KB", "--valid-size", "3KB"])
    lay.main(["--slices", str(out), "--out", str(out),
              "--arm", "un-5mb=train_20KB", "--arm", "un-50mb=train_50KB", "--arm", "un-500mb=train_100KB"])
    assert sorted(p.name for p in (out / "un-500mb").iterdir()) == ["arb", "cmn", "eng", "fra", "rus", "spa"]
    ids = lines(out / "un-5mb" / "arb" / "test_ids.txt")
    assert ids == lines(out / "un-500mb" / "cmn" / "test_ids.txt") and ids[0].startswith("doc/")


def test_variant_collision_drops_the_row_everywhere(built, tmp_path):
    """A variant that renders a training sentence exactly like a held-out one (word reordering can do
    that) gets that training row removed from every language and variant, so arms stay parallel."""
    sl_dir = _with_variants(built, tmp_path)
    held = lines(sl_dir / "eng-cf-sov" / "test.txt")[0]
    rows = lines(sl_dir / "eng-cf-sov" / "train_60KB.txt")
    victim = rows[3]
    rows[3] = held
    (sl_dir / "eng-cf-sov" / "train_60KB.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    victim_row = sl_ids(built, "train_60KB")[3][0]
    out = tmp_path / "arms"
    with pytest.raises(SystemExit, match="more than"):  # default cap 0.01% < 1 row of this tiny corpus
        lay.main(["--slices", str(sl_dir), "--out", str(out), "--arm", "un-50mb=train_60KB"])
    lay.main(["--slices", str(sl_dir), "--out", str(out), "--arm", "un-5mb=train_20KB",
              "--arm", "un-50mb=train_60KB", "--max-drop", "0.01"])
    layout = json.loads((out / "layout.json").read_text(encoding="utf-8"))
    assert layout["checks"]["dropped_training_rows"] == [victim_row]
    assert layout["checks"]["heldout_leaks"]["eng-cf-sov"] == 1
    n = len(rows) - 1
    for d in ("eng", "pes", "tur", "cmn", "eng-cf-sov", "eng-cf-identity"):
        assert len(lines(out / "un-50mb" / d / "train.txt")) == n
    assert held not in lines(out / "un-50mb" / "eng-cf-sov" / "train.txt")
    assert victim not in lines(out / "un-50mb" / "eng-cf-sov" / "train.txt")
    en_src = lines(sl_dir / "en" / "train_60KB.txt")
    assert lines(out / "un-50mb" / "eng" / "train.txt") == en_src[:3] + en_src[4:]
