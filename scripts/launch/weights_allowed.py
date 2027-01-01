"""Print ``true`` if trained weights for a language may be published, else ``false``.

Reads ``release/bible_licenses.csv`` (column ``release`` = ``weights+metrics`` or ``metrics``). Texts under
no-derivatives licences (CC BY-ND / NC-ND) stay metrics-only, because public-repo artifacts are downloadable.
Until that table exists, a fixed metrics-only list (open-release thread, Dec 20 2026) is used; unknown
languages default to ``false``.

An optional second argument names the arm. OpenSubtitles arms (``os-*``) are always metrics-only: OPUS
grants no license for that text, so weights trained on it are not published (``scdg.release.licenses``).
UN arms (``un*``) may publish weights for the six UN languages; any other non-Bible arm stays metrics-only.
"""

import csv
import sys
from pathlib import Path

TABLE = Path("release/bible_licenses.csv")
EXTRAS = Path("data/bible/extras.csv")
METRICS_ONLY = set("urd tur azj tha jav amh aii som quy gug tpi quc ipk".split())  # zul cleared with credit (owner, 2027-01-01)


NO_LICENSE_ARM_PREFIXES = ("os-",)
# the six UN languages, as ISO 639-1 or the 639-3 codes the slices and counterfactuals use
UN_LANGS = set("ar en es fr ru zh ara arb eng spa fra rus zho cmn".split())


def _same_text_as() -> dict:
    if not EXTRAS.exists():
        return {}
    with open(EXTRAS, encoding="utf-8", newline="") as f:
        return {r["lang"]: r["same_text_as"] for r in csv.DictReader(f) if r.get("same_text_as")}


def allowed(lang: str, arm: str = "") -> bool:
    if arm.startswith(NO_LICENSE_ARM_PREFIXES):
        return False
    # UN Parallel Corpus: free use with acknowledgement (release/LICENSES.md, CC BY 4.0 for weights).
    if arm.startswith("un"):
        return lang in UN_LANGS
    # The Bible licence table covers Bible texts only; other arms (synthetic, ...) stay metrics-only
    # until a licence decision for their source exists.
    if arm and not arm.startswith("bible"):
        return False
    lang = _same_text_as().get(lang, lang)  # script controls (uig-latn) carry their source text's licence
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
    print("true" if allowed(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "") else "false")
