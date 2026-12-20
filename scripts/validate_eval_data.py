#!/usr/bin/env python3
"""Check prepared evaluation sets: expected sizes and identical item ids across languages.

    python scripts/validate_eval_data.py [--processed-dir data/processed/eval]

Prints one summary line per dataset and exits non-zero on any mismatch. Prints counts only, never text,
so its output is safe to keep in CI logs.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.evaldata import belebele, flores, massive, multiblimp, xm3600  # noqa: E402
from scdg.evaldata.languages import covered  # noqa: E402

# expected items per language; None = varies by language
EXPECTED = {"flores_plus": 1012, "belebele": 900, "massive": 2974, "xm3600": None, "multiblimp": None}
LOADERS = {
    "flores_plus": lambda d, l: flores.load(d, l, "devtest"),
    "belebele": belebele.load,
    "massive": lambda d, l: massive.load(d, l, "test"),
    "xm3600": xm3600.load,
    "multiblimp": multiblimp.load,
}
ALIGNED = ("flores_plus", "belebele", "massive")  # same content, so the same ids in every language


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--processed-dir", type=Path, default=ROOT / "data" / "processed" / "eval")
    a = ap.parse_args(argv)
    errors = []
    for d, loader in LOADERS.items():
        langs = covered(d)
        sizes, idsets, missing = {}, {}, []
        for iso in langs:
            if not (a.processed_dir / d / f"{iso}.jsonl").exists():
                missing.append(iso)
                continue
            rows = loader(a.processed_dir, iso)
            sizes[iso] = len(rows)
            idsets[iso] = frozenset(str(r["id"]) for r in rows)
            if any(not (r.get("text") or r.get("good") or r.get("captions") or r.get("passage")) for r in rows):
                errors.append(f"{d}/{iso}: empty item text")
        if missing:
            errors.append(f"{d}: not prepared for {missing}")
        exp = EXPECTED[d]
        if exp is not None:
            errors += [f"{d}/{iso}: {n} items, expected {exp}" for iso, n in sizes.items() if n != exp]
        else:
            errors += [f"{d}/{iso}: no items" for iso, n in sizes.items() if n == 0]
        if d in ALIGNED and len(set(idsets.values())) > 1:
            errors.append(f"{d}: item ids differ across languages")
        lo = min(sizes.values()) if sizes else 0
        hi = max(sizes.values()) if sizes else 0
        print(f"[{d}] {len(sizes)}/{len(langs)} languages prepared, items per language {lo}-{hi}")
        if d == "xm3600":
            print("  " + ", ".join(f"{k}={v}" for k, v in sorted(sizes.items())))
        if d == "multiblimp":
            print("  " + ", ".join(f"{k}={v}" for k, v in sorted(sizes.items())))
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
