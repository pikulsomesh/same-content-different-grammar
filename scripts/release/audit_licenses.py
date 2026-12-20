"""Write release/bible_licenses.csv: the license of each language's Bible text and what we may release.

    python scripts/release/audit_licenses.py                 # fetches eBible licences.tsv at the pinned commit
    python scripts/release/audit_licenses.py --licences /path/to/ebible/metadata/licences.tsv

Cross-checks data/bible/selection.csv against BibleNLP/ebible metadata/licences.tsv; where they
disagree the stricter license wins and the row says so.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.release.licenses import audit_bible_selection, write_audit  # noqa: E402

EBIBLE_SHA = "2bde52b4c2cfd7056cf4ed07c48969647df79744"  # same pin as data/bible/prepare_bible.py
LICENCES_URL = f"https://raw.githubusercontent.com/BibleNLP/ebible/{EBIBLE_SHA}/metadata/licences.tsv"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--selection", default=str(ROOT / "data" / "bible" / "selection.csv"))
    p.add_argument("--licences", default=None, help="local licences.tsv (default: download at the pinned commit)")
    p.add_argument("--overrides", default=str(ROOT / "release" / "license_overrides.csv"))
    p.add_argument("--out", default=str(ROOT / "release" / "bible_licenses.csv"))
    args = p.parse_args(argv)

    lic = args.licences
    if lic is None:
        lic = Path(tempfile.mkdtemp()) / "licences.tsv"
        urllib.request.urlretrieve(LICENCES_URL, lic)
    rows = audit_bible_selection(args.selection, lic, args.overrides)
    write_audit(rows, args.out)
    tiers = Counter(r.release for r in rows)
    print(f"{len(rows)} languages -> {args.out}: " + ", ".join(f"{k} {v}" for k, v in sorted(tiers.items())))
    for r in rows:
        if r.release != "weights+metrics" or r.ebible_check.startswith("differs"):
            print(f"  {r.lang:4} {r.release:24} {r.license_text}  [{r.ebible_check}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
