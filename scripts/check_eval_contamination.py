#!/usr/bin/env python3
"""Fail if any prepared evaluation text shares a long n-gram with a training file.

    python scripts/check_eval_contamination.py --lang hin --train data/processed/bible/hin/train.txt

Uses 13-word n-grams, or 50-character n-grams for scripts written without spaces.
Run it for every training corpus before reporting results (it is fast).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.evaldata import belebele, flores, massive, multiblimp, xm3600  # noqa: E402
from scdg.evaldata.contamination import NO_SPACE_SCRIPTS, overlap  # noqa: E402
from scdg.evaldata.languages import select  # noqa: E402


def eval_texts(processed: Path, iso: str) -> dict[str, list[str]]:
    out = {}
    if (processed / "flores_plus" / f"{iso}.jsonl").exists():
        out["flores_plus"] = [r["text"] for s in ("dev", "devtest") for r in flores.load(processed, iso, s)]
    if (processed / "belebele" / f"{iso}.jsonl").exists():
        out["belebele"] = [r["question"] + " " + " ".join(r["choices"]) for r in belebele.load(processed, iso)]
    if (processed / "xm3600" / f"{iso}.jsonl").exists():
        out["xm3600"] = [c for r in xm3600.load(processed, iso) for c in r["captions"]]
    if (processed / "massive" / f"{iso}.jsonl").exists():
        out["massive"] = [r["text"] for s in ("dev", "test") for r in massive.load(processed, iso, s)]
    if (processed / "multiblimp" / f"{iso}.jsonl").exists():
        out["multiblimp"] = [r["good"] for r in multiblimp.load(processed, iso)]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", required=True)
    ap.add_argument("--train", type=Path, required=True, nargs="+")
    ap.add_argument("--processed-dir", type=Path, default=ROOT / "data" / "processed" / "eval")
    a = ap.parse_args(argv)
    lang = select([a.lang])[0]
    chars = (lang.code("flores_plus") or "").split("_")[-1] in NO_SPACE_SCRIPTS
    bad = 0
    for name, texts in eval_texts(a.processed_dir, a.lang).items():
        lines = (line for p in a.train for line in open(p, encoding="utf-8"))
        r = overlap(lines, texts, chars=chars)
        bad += r["n_contaminated"]
        print(f"[{name}] {a.lang}: {r['n_contaminated']}/{r['n_eval']} texts overlap ({r['ngram']}-{r['unit']} n-grams)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
