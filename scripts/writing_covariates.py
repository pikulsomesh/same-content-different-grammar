#!/usr/bin/env python3
"""Build typology/data/writing_system.csv: writing-system covariates per language.

Needs the processed Bible data (``python data/bible/prepare_bible.py all``), then:

    python scripts/writing_covariates.py

Hand-coded columns (script, script type, sources) come from
``typology/config/writing_system.csv``; measured columns are computed on each
language's training split by ``scdg.writing_system``. Rules:
``typology/docs/writing_system.md``. Runs in a few seconds.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.corpus_stats import write_csv  # noqa: E402
from scdg.writing_system import MIN_COUNT, language_row, read_train  # noqa: E402


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", type=Path, default=ROOT / "data/processed/bible")
    ap.add_argument("--config", type=Path, default=ROOT / "typology/config/writing_system.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "typology/data/writing_system.csv")
    ap.add_argument("--min-count", type=int, default=MIN_COUNT)
    a = ap.parse_args(argv)

    with open(a.config, encoding="utf-8", newline="") as f:
        config = list(csv.DictReader(f))
    rows, missing = [], []
    for c in config:
        lang = c["lang"]
        if not (a.data / lang / "train.txt").exists():
            missing.append(lang)
            continue
        row = dict(c)
        notes = row.pop("notes")
        row.update(language_row(read_train(a.data, lang), c["script_type"], a.min_count))
        row["notes"] = notes
        rows.append(row)
    if missing:
        sys.exit(f"no processed data for {', '.join(missing)} under {a.data}")
    write_csv(rows, a.out)
    print(f"wrote {len(rows)} languages to {a.out}")


if __name__ == "__main__":
    main()
