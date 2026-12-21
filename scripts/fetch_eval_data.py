#!/usr/bin/env python3
"""Download and normalise the human-written evaluation sets.

    python scripts/fetch_eval_data.py                          # all five sets, all covered languages
    python scripts/fetch_eval_data.py --datasets massive xm3600 --langs eng hin

Writes data/processed/eval/<dataset>/<iso639_3>.jsonl and data/processed/eval/manifest.json
(source URL, resolved revision and SHA-256 of every raw file). FLORES+ is gated: accept its terms
on Hugging Face and set HF_TOKEN first. Nothing here is committed, and none of it may be uploaded
anywhere public (FLORES+ terms) or used as training data.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.evaldata import DATASETS, belebele, flores, massive, multiblimp, xm3600  # noqa: E402
from scdg.evaldata.languages import select  # noqa: E402

MODULES = {"flores_plus": flores, "belebele": belebele, "xm3600": xm3600, "massive": massive,
           "multiblimp": multiblimp}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=DATASETS)
    ap.add_argument("--langs", nargs="+", help="ISO 639-3 codes from data/eval/eval_languages.csv (default: all)")
    ap.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw" / "eval")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data" / "processed" / "eval")
    ap.add_argument("--revision", default=None,
                    help="Hugging Face revision for FLORES+, Belebele, MultiBLiMP "
                         "(default: the commits pinned in data/eval/pinned_revisions.json)")
    ap.add_argument("--flores-source", default="flores_plus", choices=["flores_plus", "flores200"])
    ap.add_argument("--xm3600-zip", type=Path, help="use a local captions.zip instead of downloading")
    ap.add_argument("--massive-tar", type=Path, help="use a local MASSIVE 1.1 tarball instead of downloading")
    a = ap.parse_args(argv)
    langs = select(a.langs)
    pinned = json.loads((ROOT / "data" / "eval" / "pinned_revisions.json").read_text())
    failed = []
    for d in a.datasets:
        kw = {}
        if d in ("flores_plus", "belebele", "multiblimp"):
            kw["revision"] = a.revision or pinned.get(d, "main")
        if d == "flores_plus":
            kw["source"] = a.flores_source
        if d == "xm3600" and a.xm3600_zip:
            kw["zip_path"] = a.xm3600_zip
        if d == "massive" and a.massive_tar:
            kw["tar_path"] = a.massive_tar
        try:
            counts = MODULES[d].prepare(a.raw_dir, a.out_dir, langs, **kw)
        except Exception as e:  # keep going so one gated or unreachable source doesn't block the rest
            print(f"[{d}] FAILED: {e}", file=sys.stderr)
            failed.append(d)
            continue
        print(f"[{d}] {len(counts)} languages: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
