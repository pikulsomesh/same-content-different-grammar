"""Merge downloaded run artifacts into ``results/`` and print a short status table.

Each artifact directory holds one run's ``meta.json``, ``curve.jsonl`` and ``verse_bits.tsv``
(plus ``out.txt`` naming its destination). Checkpoints and tokenizers never reach ``results/``.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

KEEP = ("meta.json", "curve.jsonl", "verse_bits.tsv")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifacts", help="directory with one sub-directory per downloaded artifact")
    p.add_argument("--root", default=".", help="repository root")
    a = p.parse_args(argv)
    done, partial = [], []
    for d in sorted(Path(a.artifacts).iterdir()):
        dest_file = d / "out.txt"
        if not dest_file.exists():
            continue
        dest = Path(a.root) / dest_file.read_text().strip()
        dest.mkdir(parents=True, exist_ok=True)
        for name in KEEP:
            if (d / name).exists():
                shutil.copy2(d / name, dest / name)
        final = (d / "verse_bits.tsv").exists()
        bits = None
        if (d / "curve.jsonl").exists():
            lines = (d / "curve.jsonl").read_text().strip().splitlines()
            if lines:
                bits = json.loads(lines[-1])["test_bits_total"]
        (done if final else partial).append((str(dest), bits))
    for path, bits in done:
        print(f"done     {path}  test_bits_total={bits:.0f}" if bits else f"done     {path}")
    for path, bits in partial:
        print(f"PARTIAL  {path}")
    print(f"{len(done)} complete, {len(partial)} partial")


if __name__ == "__main__":
    main()
