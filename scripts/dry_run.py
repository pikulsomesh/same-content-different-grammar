#!/usr/bin/env python3
"""End-to-end dry run of the results pipeline on fake outputs for every expected run.

    python scripts/dry_run.py --out /tmp/dryrun                      # everything, registered 2000 draws
    python scripts/dry_run.py --out /tmp/dryrun --n-boot 50 --no-confirmatory --small

1. writes one fake run for every run in configs/expected_runs.yaml under <out>/results, in the exact files
   scdg.train and scdg.ngram write (scdg.analysis.dryrun); never under results/;
2. reads every run back with the analysis loader in strict mode (the format check results must pass);
3. builds the progress table (scripts/progress.py) and checks that every required run is "done";
4. runs the whole analysis (scripts/analyze.py: gates, registered R models, n-gram comparisons, figures, report)
   into <out>/analysis.

Exit status is non-zero if any step fails.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scdg.analysis import dryrun  # noqa: E402
from scdg.analysis.load import find_runs, read_run  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=None, help="work directory (default: a new temporary directory)")
    p.add_argument("--manifest", default="configs/expected_runs.yaml")
    p.add_argument("--n-boot", type=int, default=2000)
    p.add_argument("--no-confirmatory", action="store_true", help="skip the R models")
    p.add_argument("--no-figures", action="store_true")
    p.add_argument("--small", action="store_true",
                   help="fewer held-out items in the scale arms (UN 600, OpenSubtitles 800) for a quick check")
    a = p.parse_args(argv)
    out = Path(a.out or tempfile.mkdtemp(prefix="scdg-dryrun-")).resolve()
    results = out / "results"
    t0 = time.time()

    items = {"un": 600, "os": 800} if a.small else None
    keys = dryrun.generate(results, ROOT, a.manifest, include_later=True, items=items)
    print(f"[1/4] {len(keys)} fake runs -> {results} ({time.time() - t0:.0f} s)", flush=True)

    bad = []
    for path in find_runs(results):
        try:
            r = read_run(path, results, require_test_split=True)
            if r.unusable:
                bad.append(f"{path}: {r.unusable}")
        except Exception as e:  # noqa: BLE001 - report every broken run, not only the first
            bad.append(f"{path}: {e}")
    print(f"[2/4] format check: {len(keys) - len(bad)} of {len(keys)} runs read back", flush=True)
    for b in bad[:20]:
        print("   ", b)
    if bad:
        return 1

    import progress

    rc = progress.main(["--root", str(ROOT), "--manifest", a.manifest, "--results", str(results),
                        "--out", str(out / "PROGRESS.md")])
    text = (out / "PROGRESS.md").read_text()
    if rc not in (0, None) or "**Required runs:" not in text or " 0 not started" not in text:
        print("[3/4] progress table: not every required run is reported done", flush=True)
        return 1
    print(f"[3/4] progress table -> {out / 'PROGRESS.md'}", flush=True)

    cmd = [sys.executable, str(ROOT / "scripts" / "analyze.py"), "--results", str(results), "--out",
           str(out / "analysis"), "--n-boot", str(a.n_boot)]
    cmd += ["--no-confirmatory"] * a.no_confirmatory + ["--no-figures"] * a.no_figures
    print("[4/4] " + " ".join(cmd[1:]), flush=True)
    rc = subprocess.run(cmd, cwd=ROOT).returncode
    print(f"done in {time.time() - t0:.0f} s; report: {out / 'analysis' / 'report.md'}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
