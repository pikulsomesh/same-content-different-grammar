"""The Analysis workflow must be able to finish a full build of the real results (scripts/dry_run.py: the
registered R models take over an hour on the full run list)."""

from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "analysis.yml"


def test_real_build_is_not_cut_short():
    wf = yaml.safe_load(WF.read_text())
    job = wf["jobs"]["analysis"]
    assert job["timeout-minutes"] >= 240
    # a results push on main must not cancel the build in progress (results arrive hourly)
    cancel = wf["concurrency"]["cancel-in-progress"]
    assert cancel is not True and "pull_request" in str(cancel)
