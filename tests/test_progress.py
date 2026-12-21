import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import progress  # noqa: E402


def _manifest(tmp: Path) -> Path:
    (tmp / "sel.csv").write_text("lang,language\neng,English\nhin,Hindi\n")
    m = tmp / "expected.yaml"
    m.write_text(
        "groups:\n"
        "  - name: Main\n    arm: bible\n    langs: '@sel.csv:lang'\n    tokenizers: [bpe, byte]\n    seeds: [0, 1]\n"
        "  - name: Scale later\n    later: true\n    arm: [un-5mb, un-50mb]\n    langs: eng\n    tokenizers: [bpe]\n    seeds: [1]\n"
    )
    return m


def _run(results: Path, arm, lang, tok, seed, final=True):
    d = results / arm / lang / tok / f"seed{seed}"
    d.mkdir(parents=True)
    (d / "meta.json").write_text("{}")
    if final:
        (d / "verse_bits.tsv").write_text("verse_id\tbits\n")


def test_statuses_and_render(tmp_path: Path):
    groups = progress.load_groups(_manifest(tmp_path), tmp_path)
    assert len(groups[0].keys) == 8 and len(groups[1].keys) == 2
    res = tmp_path / "results"
    _run(res, "bible", "eng", "bpe", 0)
    _run(res, "bible", "eng", "bpe", 1, final=False)       # partial
    _run(res, "bible-xt", "eng__t2", "bpe", 0)             # not in the manifest
    (res / "bible" / "hin" / "bpe").mkdir(parents=True)
    (res / "bible" / "hin" / "bpe" / "seed0.jsonl").write_text('{"step": 0}\n')
    on_disk = progress.scan_results(res)
    jobs = {("bible", "eng", "byte", 0): progress.FAILED, ("bible", "eng", "byte", 1): progress.RUNNING,
            ("bible", "eng", "bpe", 0): progress.FAILED,     # older failure; committed result wins
            ("bible", "hin", "byte", 0): progress.FINISHED}      # job done, results not committed yet
    st = {k: progress.resolve(k, on_disk, jobs) for k in groups[0].keys}
    assert st[("bible", "eng", "bpe", 0)] == progress.DONE
    assert st[("bible", "eng", "bpe", 1)] == progress.PARTIAL
    assert st[("bible", "hin", "bpe", 0)] == progress.DONE
    assert st[("bible", "eng", "byte", 0)] == progress.FAILED
    assert st[("bible", "eng", "byte", 1)] == progress.RUNNING
    assert st[("bible", "hin", "byte", 0)] == progress.FINISHED
    assert st[("bible", "hin", "bpe", 1)] == progress.MISSING

    md = progress.render(groups, on_disk, jobs, now="t", github_note="")
    assert "**Required runs: 2 of 8 done (25%)**, 1 finished awaiting commit, 1 running, 2 failed, 2 not started." in md
    assert "| [Main](#main) | bible | bpe, byte | 0,1 | 8 | 2 | 1 | 1 | 2 | 2 | 25% |" in md
    assert "- `bible/eng/bpe/seed1` (partial results committed)" in md
    assert "| eng | ✅ | ⚠️ | ❌ | 🔄 | 1/4 |" in md
    assert "| Language | un-5mb bpe s1 | un-50mb bpe s1 | Done |" in md
    assert "| bible-xt | eng__t2 | bpe | 0 | ✅ |" in md


def test_job_name_and_status():
    m = progress.JOB_RE.match("bible-cf eng-cf-sov bpe s3")
    assert (m["arm"], m["lang"], m["tok"], m["seed"]) == ("bible-cf", "eng-cf-sov", "bpe", "3")
    assert progress.JOB_RE.match("plan") is None
    assert progress.job_status("in_progress", None) == progress.RUNNING
    assert progress.job_status("completed", "timed_out") == progress.FAILED
    assert progress.job_status("completed", "success") == progress.FINISHED
    assert progress.job_status("completed", "skipped") is None


def test_repo_manifest_loads():
    groups = progress.load_groups(ROOT / "configs" / "expected_runs.yaml", ROOT)
    main = next(g for g in groups if g.name == "Bible, 50 languages")
    assert len(main.keys) == 300
    md = progress.render(groups, progress.scan_results(ROOT / "results"), {}, now="t", github_note="")
    assert md.startswith("# Run progress")
