"""scripts/interim.py: which runs an interim look may include (prereg-v1 tag rule)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts import interim  # noqa: E402


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q")
    _git(r, "config", "user.email", "t@example.com")
    _git(r, "config", "user.name", "t")
    shas = []
    for i in range(3):
        (r / "f.txt").write_text(str(i))
        _git(r, "add", "f.txt")
        _git(r, "commit", "-qm", f"c{i}")
        shas.append(_git(r, "rev-parse", "HEAD"))
    return r, shas


def _run(results, arm, lang, sha, finished=True, seed=0, override=False):
    d = results / arm / lang / "bpe" / f"seed{seed}"
    d.mkdir(parents=True)
    meta = {"git_sha": sha, "eval_split": "test", "total_steps": 1}
    if override:
        meta["untagged_test_override"] = True
    (d / "meta.json").write_text(json.dumps(meta))
    if finished:
        (d / "verse_bits.tsv").write_text("verse_id\tbits\n")


def test_classify_by_tag(repo, tmp_path):
    r, (c0, c1, c2) = repo
    res = tmp_path / "results"
    _run(res, "bible", "eng", c0)                # before the tag
    _run(res, "bible", "deu", c1)                # at the tag
    _run(res, "bible", "tur", c2)                # after the tag
    _run(res, "bible", "fin", None)              # commit not recorded
    _run(res, "bible", "hun", "f" * 40)          # commit unknown to the repository
    _run(res, "bible", "hin", c2, finished=False)
    _run(res, "bible-dev", "cmn", c2)

    runs = interim.scan(res)
    assert interim.classify(runs, r, None, fetch=False) is None
    assert {x.status for x in runs if x.arm == "bible" and x.lang != "hin"} == {interim.NO_TAG}

    _git(r, "tag", "prereg-v1", c1)
    tag = interim.tag_commit(r)
    assert tag == c1
    interim.classify(runs, r, tag, fetch=False)
    got = {x.lang: x.status for x in runs}
    assert got == {"eng": interim.PRE, "deu": interim.POST, "tur": interim.POST, "fin": interim.UNKNOWN,
                   "hun": interim.UNKNOWN, "hin": interim.UNFINISHED, "cmn": interim.CHECK_ARM}

    n = interim.link_included(runs, tmp_path / "inc")
    assert n == 2
    assert sorted(p.parts[-3] for p in (tmp_path / "inc").glob("*/*/*/seed*")) == ["deu", "tur"]

    table = interim.completeness(runs, ROOT, ROOT / "configs/expected_runs.yaml")
    assert any("Bible, 50 languages" in ln and "2 / 300" in ln for ln in table)


def test_untagged_test_override_run_is_left_out(repo, tmp_path):
    r, (c0, c1, c2) = repo
    res = tmp_path / "results"
    _run(res, "bible", "tur", c2)
    _run(res, "bible", "eng", c2, override=True)  # post-tag commit, but scored under SCDG_ALLOW_UNTAGGED_TEST
    _git(r, "tag", "prereg-v1", c1)
    runs = interim.scan(res)
    interim.classify(runs, r, interim.tag_commit(r), fetch=False)
    got = {x.lang: x.status for x in runs}
    assert got == {"tur": interim.POST, "eng": interim.OVERRIDE}
    assert interim.link_included(runs, tmp_path / "inc") == 1


def test_no_sha_counts_when_committed_after_tag(repo):
    r, (c0, c1, c2) = repo
    _git(r, "tag", "prereg-v1", c1)
    res = r / "results"
    _run(res, "bible-ngram", "eng", None)
    _git(r, "add", "results")
    _git(r, "commit", "-qm", "results after the tag")
    _run(res, "bible-ngram", "deu", None)        # not committed at all
    runs = interim.scan(res)
    interim.classify(runs, r, interim.tag_commit(r), fetch=False)
    assert {x.lang: x.status for x in runs} == {"eng": interim.POST_COMMITTED, "deu": interim.UNKNOWN}
    assert [x.lang for x in runs if x.included] == ["eng"]
