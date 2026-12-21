"""Score the byte 5-gram compression baseline (scdg.ngram) for every language directory under a root.

    python scripts/ngram_baseline.py --root data/processed/bible --split dev        # checks, any time
    python scripts/ngram_baseline.py --root data/processed/bible                    # test books: after prereg-v1

Every sub-directory with ``train.txt`` and ``<split>.txt`` is one run: the 50 languages, the extras
(uig-latn, arb-latn) and any counterfactual variants (<lang>-cf-<variant>) built beside them. Results
go to ``results/<arm>/<lang>/byte/seed0/`` (default arm ``bible-ngram``; ``bible-ngram-char`` for the
exploratory character model; a ``-dev`` suffix for the dev split, which the analysis never reads as a
test result). The tokenizer directory is ``byte`` for both units: the run is compared with the neural
byte runs, and the unit is recorded in meta.json. The model is deterministic, so there is
one "seed".

The prereg forbids scoring the held-out test books before the ``prereg-v1`` tag; with ``--split test``
this script refuses to run unless that tag exists in the checkout.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from scdg.ngram import DEFAULT_ORDER, run

PREREG_TAG = "prereg-v1"


def tag_exists(tag: str = PREREG_TAG) -> bool:
    r = subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], capture_output=True)
    return r.returncode == 0


def lang_dirs(root: Path, split: str, only: list[str] | None = None) -> list[Path]:
    dirs = sorted(p for p in root.iterdir() if p.is_dir() and (p / "train.txt").exists() and (p / f"{split}.txt").exists())
    if only:
        dirs = [p for p in dirs if p.name in set(only)]
    return dirs


def _one(job):
    d, out, order, split, unit = job
    return run(d, out, order, split, d.name, unit)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", type=Path, default=Path("data/processed/bible"))
    ap.add_argument("--results", type=Path, default=Path("results"))
    ap.add_argument("--arm", default=None, help="default: bible-ngram (test) or bible-ngram-dev (dev)")
    ap.add_argument("--split", default="test", choices=["test", "dev"])
    ap.add_argument("--langs", default="", help="comma list of directory names (default: all)")
    ap.add_argument("--order", type=int, default=DEFAULT_ORDER)
    ap.add_argument("--unit", default="byte", choices=["byte", "char"], help="byte = registered; char = exploratory")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args(argv)
    if args.split == "test" and not tag_exists():
        print(f"refusing to score test books: git tag {PREREG_TAG} not found (prereg section 3). "
              "Use --split dev for checks.", file=sys.stderr)
        return 2
    arm = args.arm or ("bible-ngram" + ("-char" if args.unit == "char" else "") + ("-dev" if args.split == "dev" else ""))
    dirs = lang_dirs(args.root, args.split, [x for x in args.langs.split(",") if x] or None)
    if not dirs:
        print(f"no language directories with train.txt and {args.split}.txt under {args.root}", file=sys.stderr)
        return 1
    jobs = [(d, args.results / arm / d.name / "byte" / "seed0", args.order, args.split, args.unit) for d in dirs]
    with ProcessPoolExecutor(args.jobs) as ex:
        rows = list(ex.map(_one, jobs))
    print(f"\n{len(rows)} runs -> {args.results / arm}")
    print("| lang | bits/byte | bits/verse |\n| --- | ---: | ---: |")
    for r in sorted(rows, key=lambda r: r["bits_per_verse"]):
        print(f"| {r['lang']} | {r['bits_per_byte']} | {r['bits_per_verse']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
