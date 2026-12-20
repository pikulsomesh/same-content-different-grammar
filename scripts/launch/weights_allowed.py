"""Print ``true`` if trained weights for a language may be published, else ``false``.

Reads ``release/bible_licenses.csv`` (column ``release`` = ``weights+metrics`` or ``metrics``). Texts under
no-derivatives licences (CC BY-ND / NC-ND) stay metrics-only, because public-repo artifacts are downloadable.
Until that table exists, a fixed metrics-only list (open-release thread, Dec 20 2026) is used; unknown
languages default to ``false``.
"""

import csv
import sys
from pathlib import Path

TABLE = Path("release/bible_licenses.csv")
METRICS_ONLY = set("urd tur azj tha jav amh aii som quy gug tpi quc ipk zul".split())  # zul pending


def allowed(lang: str) -> bool:
    if TABLE.exists():
        with open(TABLE, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if (row.get("lang") or row.get("iso639_3") or "").strip() == lang:
                    return (row.get("release") or "").strip() == "weights+metrics"
        return False
    selection = Path("data/bible/selection.csv")
    if selection.exists():
        with open(selection, encoding="utf-8", newline="") as f:
            known = {(r.get("lang") or "").strip() for r in csv.DictReader(f)}
        return lang in known and lang not in METRICS_ONLY
    return False


if __name__ == "__main__":
    print("true" if allowed(sys.argv[1]) else "false")
