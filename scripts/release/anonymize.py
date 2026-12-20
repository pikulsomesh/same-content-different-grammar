"""Build the anonymous review mirror (directory + zip) from the files git tracks.

    python scripts/release/anonymize.py --out /tmp/scdg-anon

Exits non-zero if any identity string survives. See release/ANONYMOUS_MIRROR.md for the full plan.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.release.anonymize import MAX_ZIP_BYTES, anonymize  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="/tmp/scdg-anon")
    p.add_argument("--terms", default=str(ROOT / "release" / "anon_terms.txt"))
    p.add_argument("--exclude", nargs="*", default=[], help="extra paths to leave out (dirs end with /)")
    p.add_argument("--no-zip", action="store_true")
    args = p.parse_args(argv)
    rep = anonymize(ROOT, args.out, args.terms, extra_exclude=tuple(args.exclude), make_zip=not args.no_zip)
    print(f"{rep.files} files -> {args.out}")
    for pat, n in sorted(rep.replaced.items()):
        print(f"  replaced {n:4d} x {pat}")
    if rep.leaks:
        print("IDENTITY LEAKS (mirror not zipped):")
        for leak in rep.leaks:
            print("  " + leak)
        return 1
    if rep.zip_bytes:
        mb = rep.zip_bytes / 1024 / 1024
        print(f"zip: {args.out}.zip ({mb:.1f} MB){'  OVER the 100 MB NeurIPS limit' if rep.zip_bytes > MAX_ZIP_BYTES else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
