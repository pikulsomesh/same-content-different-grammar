#!/usr/bin/env python3
"""Build the handoff bundle: the zip that, with this repository, lets a collaborator take over the study.

    python scripts/handoff/build_bundle.py --outside /mnt/project-files/handoff/outside
    python scripts/handoff/build_bundle.py --outside DIR --final      # camera-ready: `make arxiv`, no drafts
    python scripts/handoff/build_bundle.py --check                    # only the checks, no bundle

Steps (each one prints what it did; the checklist is docs/HANDOFF_CHECKLIST.md):

1. Read ``interim/`` from the ``progress`` branch (or ``--interim DIR``) and regenerate
   ``docs/generated/VERDICTS.md`` with ``scripts/handoff/verdicts.py``.
2. Check that ``docs/NEGATIVE_RESULTS.md`` is stamped with the same analysis build ("**As of:**" line), and that
   every repository path named in ``HANDOFF.md``, ``docs/NEGATIVE_RESULTS.md`` and ``docs/DECISIONS.md`` exists.
   A stale stamp or a missing path is an error unless ``--allow-stale``.
3. Build the papers in ``paper/`` (``make acl``, ``make check-acl`` (8 pages), ``make``, ``make neurips``, ``make check``, ``make check-neurips`` and
   ``make arxiv-draft``, or ``make arxiv`` with ``--final``). Needs latexmk and TeX Live (see README.md).
4. Assemble ``<out>/scdg-handoff-<date>/``: the three handoff documents, the generated verdicts, the PDFs and
   arXiv source, a snapshot of ``interim/`` and ``results/PROGRESS.md``, and every ``--outside`` directory
   (documents that live outside git: exported Claude Docs and decks, working notes, project notes, the brief).
5. Write the bundle README (commit, analysis stamp, contents) and zip it.

Training text, weights and the synthetic corpus are never put in the bundle (licences; see HANDOFF.md).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verdicts

DOCS = ["HANDOFF.md", "docs/NEGATIVE_RESULTS.md", "docs/DECISIONS.md"]
SKIP_PREFIXES = ("interim/", "working-notes", "results/PROGRESS", "MyDrive", "build/")
SEARCH_DIRS = ["", ".github/workflows", "scripts", "docs", "src/scdg/analysis", "paper", "configs", "src/scdg"]


def sh(cmd, cwd=ROOT, check=True, **kw):
    print("+", " ".join(map(str, cmd)), flush=True)
    return subprocess.run(cmd, cwd=cwd, check=check, **kw)


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout.strip()


def referenced_paths(doc: Path) -> set[str]:
    text = doc.read_text(encoding="utf-8")
    cands = set(re.findall(r"`([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+/?)`", text))
    cands |= set(re.findall(r"\]\((?!https?:|#)([^)#\s]+)\)", text))
    return {c for c in cands if "*" not in c and "<" not in c and not c.startswith(SKIP_PREFIXES)}


def missing_paths() -> list[str]:
    missing = []
    for d in DOCS:
        base = (ROOT / d).parent
        for c in sorted(referenced_paths(ROOT / d)):
            if (base / c).exists() or any((ROOT / s / c).exists() for s in SEARCH_DIRS):
                continue
            missing.append(f"{d}: {c}")
    return missing


def stamp_of(doc: Path) -> str | None:
    m = re.search(r"\*\*As of:\*\*[^\n]*?(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC)", doc.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def build_papers(final: bool) -> list[Path]:
    paper = ROOT / "paper"
    targets = ["acl", "check-acl", "all", "neurips", "check", "check-neurips", "arxiv" if final else "arxiv-draft"]
    for t in targets:
        sh(["make", t], cwd=paper)
    src = next((p for p in [paper / "arxiv.tar.gz", paper / "arxiv-draft.tar.gz"] if p.exists()), None)
    return [paper / "acl.pdf", paper / "main.pdf", paper / "neurips.pdf"] + ([src] if src else [])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--outside", action="append", default=[],
                    help="directory of material kept outside git, copied into the bundle root (repeatable)")
    ap.add_argument("--interim", help="local interim/ directory instead of the progress branch")
    ap.add_argument("--ref", default="origin/progress")
    ap.add_argument("--out", default=str(ROOT / "build" / "handoff"))
    ap.add_argument("--final", action="store_true", help="build the camera-ready arXiv bundle (make arxiv)")
    ap.add_argument("--skip-papers", action="store_true", help="do not build PDFs (no TeX installed)")
    ap.add_argument("--allow-stale", action="store_true", help="warn instead of failing on the checks")
    ap.add_argument("--check", action="store_true", help="run steps 1-2 only")
    args = ap.parse_args(argv)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        interim = Path(args.interim) if args.interim else verdicts.fetch_interim(args.ref, tmp)
        meta = json.loads((interim / "interim.json").read_text())
        gen = (ROOT / "docs" / "generated" / "VERDICTS.md")
        gen.parent.mkdir(parents=True, exist_ok=True)
        gen.write_text(verdicts.build(interim), encoding="utf-8")
        print(f"wrote {gen.relative_to(ROOT)} from the build of {meta.get('generated')}")

        problems = []
        stamp = stamp_of(ROOT / "docs" / "NEGATIVE_RESULTS.md")
        if stamp != meta.get("generated"):
            problems.append(f"docs/NEGATIVE_RESULTS.md is stamped {stamp!r} but the latest analysis build is "
                            f"{meta.get('generated')!r}: update it from docs/generated/VERDICTS.md")
        problems += [f"missing path named in {m}" for m in missing_paths()]
        if git("status", "--porcelain", "--untracked-files=no"):
            problems.append("the working tree has uncommitted changes: commit them so the bundle names a commit")
        for p in problems:
            print(("WARNING: " if args.allow_stale else "ERROR: ") + p)
        if problems and not args.allow_stale:
            return 1
        if args.check:
            print("checks passed" if not problems else "checks finished with warnings")
            return 0

        date = dt.datetime.now(dt.timezone.utc).date().isoformat()
        name = f"scdg-handoff-{date}"
        out = Path(args.out)
        dest = out / name
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)

        for d in DOCS:
            shutil.copy2(ROOT / d, dest / Path(d).name)
        shutil.copy2(gen, dest / "VERDICTS.md")

        papers = []
        if not args.skip_papers:
            kind = "final" if args.final else "draft"
            (dest / "papers").mkdir()
            for p in build_papers(args.final):
                stem = {"acl.pdf": f"scdg-acl-arr-{kind}-{date}.pdf", "main.pdf": f"scdg-arxiv-{kind}-{date}.pdf", "neurips.pdf": f"scdg-neurips-layout-{kind}-{date}.pdf"}
                target = dest / "papers" / stem.get(p.name, f"scdg-arxiv-source-{kind}-{date}.tar.gz")
                shutil.copy2(p, target)
                papers.append(target.name)

        shutil.copytree(interim, dest / "interim" / "interim")
        try:
            progress = subprocess.run(["git", "-C", str(ROOT), "show", f"{args.ref}:results/PROGRESS.md"],
                                      check=True, capture_output=True).stdout
            (dest / "interim" / "results").mkdir(parents=True)
            (dest / "interim" / "results" / "PROGRESS.md").write_bytes(progress)
        except subprocess.CalledProcessError:
            print("note: no results/PROGRESS.md on", args.ref)

        outside_items = []
        for o in args.outside:
            for item in sorted(Path(o).iterdir()):
                if item.name in {"README.md"} or item.name.startswith("."):
                    continue
                target = dest / item.name
                if item.is_dir():
                    shutil.copytree(item, target, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, target)
                outside_items.append(item.name)

        commit = git("rev-parse", "--short", "HEAD")
        branch = git("rev-parse", "--abbrev-ref", "HEAD")
        lines = [
            "# Same Content, Different Grammar: handoff bundle",
            "",
            "Everything a collaborator needs that is not in the code repository",
            "(https://github.com/pikulsomesh/same-content-different-grammar). Read `HANDOFF.md` first.",
            "",
            (f"Built {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M UTC} by `scripts/handoff/build_bundle.py` "
             f"from commit `{commit}` (branch `{branch}`). Results: analysis build of {meta.get('generated')} "
             f"({meta.get('n_included')} runs, gate outcome `{meta.get('gate')}`). Papers: "
             f"{'final (make arxiv)' if args.final else 'drafts'}."),
            "",
            "| Item | What it is |",
            "|---|---|",
            "| `HANDOFF.md` | Start-here guide (copy of the repository file) |",
            "| `NEGATIVE_RESULTS.md` | Every negative, null, inconclusive, failed or abandoned result, with sources |",
            "| `DECISIONS.md` | Dated decision log |",
            "| `VERDICTS.md` | Every registered verdict, generated from the analysis build |",
            *[f"| `papers/{p}` | {'PDF' if p.endswith('.pdf') else 'LaTeX source bundle'} |" for p in papers],
            "| `interim/` | The analysis build (`interim/INTERIM.md`, tables, figures) and the run board |",
            *[f"| `{i}` | Kept outside git (see HANDOFF.md, \"What is outside the repository\") |" for i in outside_items],
            "",
            ("Not included: training text (licences forbid redistribution; the repository rebuilds it), model "
             "weights (see HANDOFF.md) and the synthetic corpus (GitHub release `synth-corpus-v1`)."),
        ]
        (dest / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        zip_path = shutil.make_archive(str(out / name), "zip", root_dir=out, base_dir=name)
        print(f"bundle: {zip_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
