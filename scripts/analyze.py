#!/usr/bin/env python3
"""Rebuild the whole analysis (tables, gate checks G1-G3, regressions, figures, report) in one command.

    python scripts/analyze.py                         # real results: results/ + typology/languages.csv
    python scripts/analyze.py --fake                  # synthetic results with known effects (for testing)
    python scripts/analyze.py --results R --languages L --out O

Everything goes to build/analysis/ (or build/fake-analysis/ with --fake); see report.md there.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scdg.analysis.__main__ import main  # noqa: E402

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--fake" in argv:
        argv.remove("--fake")
        main(["fake", "--out", "build/fake/results"])
        argv = ["build", "--results", "build/fake/results", "--languages", "build/fake/languages.csv",
                "--out", "build/fake-analysis", *argv]
    else:
        argv = ["build", *argv]
    sys.exit(main(argv))
