import importlib.util
import sys
from pathlib import Path

import pytest

# The analysis tests need the extras (pip install -e ".[analysis]"); without them this folder is skipped.
MISSING = [m for m in ("pandas", "scipy", "statsmodels", "matplotlib") if importlib.util.find_spec(m) is None]
if MISSING:
    collect_ignore_glob = ["test_*.py"]
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from scdg.analysis import fake

SMALL_LANGS = ["eng", "deu", "spa", "fra", "rus", "hin", "ben", "tam", "tel", "tur", "jpn", "kor", "fin", "hun", "cmn",
               "tha", "arb", "swh", "zul", "yor", "ind", "tgl", "pes", "heb", "epo", "mya", "hat"]


@pytest.fixture(scope="session")
def fake_tree(tmp_path_factory):
    """A small synthetic results tree: (results root, language table path, truth)."""
    base = tmp_path_factory.mktemp("fake")
    truth = fake.generate(base / "results", n_items=60, seeds=3, cf_seeds=5, n_checkpoints=10, langs=SMALL_LANGS, seed=1)
    return base / "results", base / "languages.csv", truth


@pytest.fixture(scope="session")
def loaded(fake_tree):
    from scdg.analysis.load import load_languages, load_results

    root, langs, _ = fake_tree
    return load_results(root), load_languages(langs)


def write_run_dir(root, arm="bible", lang="eng", tok="bpe", seed=0, totals=(100.0, 40.0, 30.0, 20.0),
                  final=(8.0, 12.0), dev=None, meta_extra=None, finished=True):
    """Write one run in the trainer's run-directory format; returns its path.

    ``totals`` are test_bits_total at evenly spaced checkpoints, the first at step 0 (untrained model).
    ``dev`` gives dev_bits_total per checkpoint (``None`` entries allowed). ``finished=False`` mimics a run
    stopped early (e.g. by a non-finite loss): no final evaluation and no verse_bits.tsv.
    """
    import json

    d = Path(root) / arm / lang / tok / f"seed{seed}"
    d.mkdir(parents=True, exist_ok=True)
    n = len(totals) - 1
    total_steps = 10 * n
    (d / "meta.json").write_text(json.dumps({"total_steps": total_steps, **(meta_extra or {})}))
    k = len(totals) if finished else max(1, len(totals) - 2)
    recs = []
    for i in range(k):
        scale = totals[i] / sum(final)
        rec = {"step": 10 * i, "test_bits_total": totals[i], "verse_bits": [round(b * scale, 4) for b in final]}
        if dev is not None:
            rec["dev_bits_total"] = dev[i]
        recs.append(json.dumps(rec))
    (d / "curve.jsonl").write_text("\n".join(recs) + "\n")
    if finished:
        rows = "".join(f"v{j}\t{b}\t3\t9\n" for j, b in enumerate(final))
        (d / "verse_bits.tsv").write_text("verse_id\tbits\ttokens\tbytes\n" + rows)
    return d


@pytest.fixture
def write_run():
    return write_run_dir
