import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import scale_ranking_probe as probe  # noqa: E402


def _write(base: Path, arm: str, lang: str, tok: str, ids, bits, seed=0):
    d = base / arm / lang / tok / f"seed{seed}"
    d.mkdir(parents=True)
    lines = ["verse_id\tbits\ttokens\tbytes"] + [f"{i}\t{b}\t1\t1" for i, b in zip(ids, bits)]
    (d / "verse_bits.tsv").write_text("\n".join(lines) + "\n")


def test_rankings_and_swaps(tmp_path):
    bible_ids = [f"GAL {c}:{v}" for c in (1, 2, 3) for v in (1, 2)]
    os_ids = [f"film{c}#{r}" for c in (1, 2, 3) for r in (1, 2)]
    scale = {"eng": 10.0, "fra": 20.0, "rus": 40.0}
    for k, (lang, v) in enumerate(scale.items()):
        _write(tmp_path, "bible", lang, "bpe", bible_ids, [v * (1 + 0.01 * i) for i in range(6)])
        _write(tmp_path, "os-5mb", lang, "bpe", os_ids, [v + i for i in range(6)])
    # A second English translation that is the hardest language makes the Bible ranking disagree.
    _write(tmp_path, "bible-xt", "eng__alt", "bpe", bible_ids, [80.0] * 6)
    out = tmp_path / "r.md"
    js = tmp_path / "r.json"
    assert probe.main(["--results", str(tmp_path), "--reps", "50", "--out", str(out), "--json", str(js)]) == 0
    text = out.read_text()
    assert "## os-5mb/bpe vs bible/bpe" in text
    assert "Spearman rho = **1.00**" in text
    assert "Second translation for eng__alt: rho = -0.50" in text


def test_cluster_of():
    assert probe.cluster_of("bible", "GAL 1:1-3") == "GAL 1"
    assert probe.cluster_of("os-5mb", "1943/36506#3251") == "1943/36506"
    assert probe.cluster_of("un-5mb", "1997/a/res/51/183#64263") == "1997/a/res/51/183"
