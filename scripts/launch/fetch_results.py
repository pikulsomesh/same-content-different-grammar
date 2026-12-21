"""Pull finished per-run artifacts from Actions into ``results/`` so they can be committed.

Each train-matrix job uploads one small artifact (``<arm>-<lang>-<tok>-seed<k>``) holding ``out.txt``,
``meta.json``, ``curve.jsonl`` and ``verse_bits.tsv``. This script lists the repository's artifacts with
``gh api``, keeps those of complete runs (``verse_bits.tsv`` present) whose destination does not exist
yet, and writes them under ``results/``. Partial runs (timeouts) are reported, never committed.

    python scripts/launch/fetch_results.py --repo owner/name [--arm bible] [--dry-run]
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import zipfile
from pathlib import Path

KEEP = ("meta.json", "curve.jsonl", "verse_bits.tsv")
SKIP_PREFIXES = ("weights-", "results-")


def gh(*args: str, binary: bool = False):
    out = subprocess.run(["gh", "api", *args], check=True, capture_output=True)
    return out.stdout if binary else json.loads(out.stdout)


def list_artifacts(repo: str):
    page = 1
    while True:
        data = gh(f"repos/{repo}/actions/artifacts?per_page=100&page={page}")
        arts = data.get("artifacts", [])
        if not arts:
            return
        yield from arts
        page += 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", required=True)
    p.add_argument("--arm", default=None, help="only artifacts of this arm (prefix match '<arm>-')")
    p.add_argument("--root", default=".")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    root = Path(a.root)
    added, partial, seen = [], [], set()
    for art in list_artifacts(a.repo):  # newest first, so the latest attempt of a run wins
        name = art["name"]
        # pilot arms (e.g. bible-pilot) are pipeline checks, never results
        if art.get("expired") or name.startswith(SKIP_PREFIXES) or "-pilot-" in name or name in seen:
            continue
        if a.arm and not name.startswith(a.arm + "-"):
            continue
        seen.add(name)
        blob = gh(f"repos/{a.repo}/actions/artifacts/{art['id']}/zip", binary=True)
        z = zipfile.ZipFile(io.BytesIO(blob))
        names = set(z.namelist())
        if "out.txt" not in names:
            continue
        dest = root / z.read("out.txt").decode().strip()
        if not str(dest.relative_to(root)).startswith("results/"):
            raise SystemExit(f"{name}: refusing destination {dest}")
        if "verse_bits.tsv" not in names:
            partial.append(name)
            continue
        if (dest / "verse_bits.tsv").exists():
            continue
        added.append(str(dest))
        if not a.dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            for f in KEEP:
                if f in names:
                    (dest / f).write_bytes(z.read(f))
    for d in added:
        print("added  ", d)
    for n in partial:
        print("partial", n)
    print(f"{len(added)} new complete runs, {len(partial)} partial")


if __name__ == "__main__":
    main()
