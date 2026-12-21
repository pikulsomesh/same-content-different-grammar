#!/usr/bin/env python3
"""Turn slicer output into one trainer data directory per scale arm and language.

``data/un/prepare_un_slices.py`` writes ``<slices>/<code>/{train_<size>,valid,test}.txt`` plus
``<slices>/ids/<split>.tsv``. The trainer (``python -m scdg.train --data <dir>``) reads
``<dir>/train.txt``, ``<dir>/test.txt`` and optional ``dev.txt``, each with ``<split>_ids.txt``. This
script writes, for every arm ``NAME=train_<size>``::

    <out>/<arm>/<lang>/train.txt       the arm's nested training slice
    <out>/<arm>/<lang>/test.txt        held-out test movies/documents (same for every arm)
    <out>/<arm>/<lang>/test_ids.txt    "<doc id>#<source row>", identical in every language
    <out>/<arm>/<lang>/dev.txt         the slicer's valid split (pilots score this, never test)
    <out>/<arm>/<lang>/dev_ids.txt
    <out>/layout.json                  arms, language map, line counts and the checks below

Languages are renamed from corpus codes (OPUS ``en``, ``zh_cn``) to the ISO 639-3 codes the analysis
uses (``eng``, ``cmn``) so results land in ``results/<arm>/<lang>/...``.

Counterfactual variants that ``python -m scdg.counterfactual.slices`` wrote next to the languages
(``<slices>/eng-cf-<variant>/<split>.txt``, same line order as the source slice) are laid out the same
way under their own names (``<out>/un-500mb/eng-cf-sov/``), with the same item ids. By default every
``*-cf-*`` directory except ``*-cf-handcheck`` is included (``--variants``).

Used for both scale corpora:

    # OpenSubtitles (data/nway/build_opensubs.sh does this)
    python data/nway/layout_arms.py --slices data/processed/opensubs/slices --out data/processed/opensubs \
        --arm os-5mb=train_5MB --arm os-smax=train_15MB
    # UN six-way, plus the H1b English variants
    python data/nway/layout_arms.py --slices data/processed/un --out data/processed/un \
        --arm un-5mb=train_5MB --arm un-50mb=train_50MB --arm un-500mb=train_500MB

Before writing anything it checks, and refuses to continue if any check fails:

* every split has the same number of lines in every language (content-parallel held-out sets);
* no empty line in any held-out split (the trainer refuses empty items);
* no source row and no document appears in both a training slice and a held-out split;
* no training line in any language matches a held-out line of that language after case folding and
  removing punctuation and spaces (the PR 15 leak check, recomputed on the written files);
* the slices are nested (each smaller slice is a prefix-subset of the next).

Text files are hard-linked where the file system allows it (the slices are large and identical
across arms), otherwise copied. Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

# OPUS / UN corpus code -> ISO 639-3 code used by the analysis (src/scdg/analysis/fake.py OS_LANGS)
DEFAULT_LANG_MAP = {
    "en": "eng", "fr": "fra", "es": "spa", "ar": "arb", "ru": "rus", "zh_cn": "cmn", "zh": "cmn",
    "tr": "tur", "fa": "pes", "hu": "hun", "fi": "fin",
}
HELDOUT = {"test": "test", "valid": "dev"}  # slicer split -> trainer split
_NON_WORD = re.compile(r"[\W_]+")


def loose_key(text: str) -> bytes | None:
    core = _NON_WORD.sub("", text.casefold())
    return hashlib.blake2b(core.encode("utf-8"), digest_size=8).digest() if core else None


def read_ids(path: Path) -> list[tuple[int, str]]:
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        if header[:2] != ["source_line", "doc_id"]:
            raise SystemExit(f"error: {path} does not start with 'source_line<TAB>doc_id'")
        rows = []
        for line in f:
            row, doc = line.rstrip("\n").split("\t", 1)
            rows.append((int(row), doc))
    return rows


def parse_arm(text: str) -> tuple[str, str]:
    name, sep, split = text.partition("=")
    if not sep or not name or not split.startswith("train_"):
        raise argparse.ArgumentTypeError(f"bad --arm {text!r}; use NAME=train_<size>, e.g. os-5mb=train_5MB")
    return name, split


def parse_map(text: str) -> dict[str, str]:
    out = {}
    for item in text.split(","):
        k, sep, v = item.strip().partition("=")
        if not sep:
            raise argparse.ArgumentTypeError(f"bad --lang-map entry {item!r}; use code=iso, e.g. zh_cn=cmn")
        out[k] = v
    return out


def count_lines(path: Path) -> int:
    with open(path, "rb") as f:
        return sum(1 for _ in f)


def iter_text(path: Path):
    with open(path, encoding="utf-8", newline="\n") as f:
        for x in f:
            yield x[:-1] if x.endswith("\n") else x


def check(slices: Path, dirs: list[str], arms: list[tuple[str, str]], max_drop_frac: float = 0.0) -> dict:
    """Run every check over the language and variant directories; return a summary
    (raise SystemExit on the first failure).

    A training row whose text in any directory matches a held-out line of that directory is listed in
    ``summary["dropped_training_rows"]`` (source rows), to be left out of every directory so the arms stay
    parallel. The slicer already removes such rows for the languages; a counterfactual variant can still
    map two different sentences to one string (e.g. a reordering). More than ``max_drop_frac`` of the
    largest slice is an error."""
    splits = list(HELDOUT) + sorted({s for _, s in arms}, key=lambda s: read_ids_len(slices, s))
    ids = {s: read_ids(slices / "ids" / f"{s}.tsv") for s in splits}
    summary: dict = {"lines": {}}
    for s in splits:
        for c in dirs:
            if not (slices / c / f"{s}.txt").exists():
                raise SystemExit(f"error: {c}/{s}.txt is missing")
        n = {c: count_lines(slices / c / f"{s}.txt") for c in dirs}
        if len(set(n.values())) != 1 or next(iter(n.values())) != len(ids[s]):
            raise SystemExit(f"error: {s} is not parallel: lines per language {n}, ids {len(ids[s])}")
        summary["lines"][s] = len(ids[s])

    held_rows = {r for s in HELDOUT for r, _ in ids[s]}
    held_docs = {d for s in HELDOUT for _, d in ids[s]}
    if {r for r, _ in ids["test"]} & {r for r, _ in ids["valid"]}:
        raise SystemExit("error: test and valid share source rows")
    train_splits = splits[len(HELDOUT):]
    for s in train_splits:
        rows = {r for r, _ in ids[s]}
        if rows & held_rows:
            raise SystemExit(f"error: {s} shares {len(rows & held_rows)} source rows with held-out splits")
        docs = {d for _, d in ids[s]} & held_docs
        if docs:
            raise SystemExit(f"error: {s} shares {len(docs)} documents with held-out splits, e.g. {sorted(docs)[:3]}")
    for small, large in zip(train_splits, train_splits[1:]):
        if not {r for r, _ in ids[small]} <= {r for r, _ in ids[large]}:
            raise SystemExit(f"error: {small} is not nested inside {large}")
    largest_rows = [r for r, _ in ids[train_splits[-1]]]
    del ids

    leaks: dict[str, int] = {}
    drop: set[int] = set()
    largest = train_splits[-1]
    for c in dirs:
        held_keys = set()
        for s in HELDOUT:
            for i, t in enumerate(iter_text(slices / c / f"{s}.txt")):
                if not t.strip():
                    raise SystemExit(f"error: {c}/{s}.txt has an empty line at line {i + 1}")
                if (k := loose_key(t)) is not None:
                    held_keys.add(k)
        # nested slices: checking the largest covers every smaller one
        hits = [largest_rows[i] for i, t in enumerate(iter_text(slices / c / f"{largest}.txt"))
                if loose_key(t) in held_keys]
        leaks[c] = len(hits)
        drop.update(hits)
    if len(drop) > max_drop_frac * len(largest_rows):
        raise SystemExit(f"error: training lines match held-out lines (case/punctuation-insensitive) in "
                         f"{len(drop):,} rows, more than {max_drop_frac:.2%} of training: {leaks}")
    summary["heldout_leaks"] = leaks
    summary["dropped_training_rows"] = sorted(drop)
    summary["heldout_documents"] = len(held_docs)
    return summary


def read_ids_len(slices: Path, split: str) -> int:
    with open(slices / "ids" / f"{split}.tsv", encoding="utf-8") as f:
        return sum(1 for _ in f)


def place(src: Path, dst: Path, link: bool) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    if link:
        try:
            os.link(src, dst)
            return
        except OSError:
            pass
    shutil.copyfile(src, dst)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--slices", required=True, type=Path, help="output directory of prepare_un_slices.py")
    p.add_argument("--out", required=True, type=Path, help="root for <arm>/<lang>/ trainer directories")
    p.add_argument("--arm", action="append", type=parse_arm, required=True,
                   help="NAME=train_<size>, repeatable (e.g. --arm os-5mb=train_5MB --arm os-smax=train_15MB)")
    p.add_argument("--langs", nargs="+", default=None, help="corpus codes to lay out (default: from manifest.json)")
    p.add_argument("--lang-map", type=parse_map, default={}, help="extra code=iso entries, comma separated")
    p.add_argument("--variants", nargs="*", default=None,
                   help="counterfactual variant directories under --slices to lay out too (default: every "
                   "*-cf-* directory except *-cf-handcheck; pass --variants with no names for none)")
    p.add_argument("--max-drop", type=float, default=0.0001,
                   help="largest share of training rows that may be dropped for held-out overlap found here "
                   "(default 0.0001 = 0.01%%); more is an error")
    p.add_argument("--copy", action="store_true", help="always copy instead of hard-linking")
    args = p.parse_args(argv)

    manifest = json.loads((args.slices / "manifest.json").read_text(encoding="utf-8"))
    codes = args.langs or list(manifest["source_files"])
    lang_map = {**DEFAULT_LANG_MAP, **args.lang_map}
    missing = [c for c in codes if c not in lang_map]
    if missing:
        p.error(f"no ISO 639-3 code for {missing}; pass --lang-map")
    if len({lang_map[c] for c in codes}) != len(codes):
        p.error("two corpus codes map to the same language")
    for name, split in args.arm:
        if split not in manifest["splits"]:
            p.error(f"{split} not in {args.slices}/manifest.json (have {sorted(manifest['splits'])})")

    if args.variants is None:
        variants = sorted(d.name for d in args.slices.glob("*-cf-*") if d.is_dir() and not d.name.endswith("-cf-handcheck"))
    else:
        variants = list(args.variants)
    names = {c: lang_map[c] for c in codes} | {v: v for v in variants}
    if len(set(names.values())) != len(names):
        p.error("two directories map to the same output name")

    summary = check(args.slices, codes + variants, args.arm, args.max_drop)
    drop = set(summary["dropped_training_rows"])
    for s in HELDOUT:
        ids = read_ids(args.slices / "ids" / f"{s}.tsv")
        id_text = "".join(f"{doc}#{row}\n" for row, doc in ids)
        for name, _ in args.arm:
            for c in names:
                d = args.out / name / names[c]
                place(args.slices / c / f"{s}.txt", d / f"{HELDOUT[s]}.txt", not args.copy)
                (d / f"{HELDOUT[s]}_ids.txt").write_text(id_text, encoding="utf-8")
    for name, split in args.arm:
        keep = None
        if drop:
            keep = [r not in drop for r, _ in read_ids(args.slices / "ids" / f"{split}.tsv")]
            summary.setdefault("train_lines_after_drop", {})[name] = sum(keep)
        for c in names:
            dst = args.out / name / names[c] / "train.txt"
            if keep is None:
                place(args.slices / c / f"{split}.txt", dst, not args.copy)
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists() or dst.is_symlink():
                dst.unlink()
            with open(dst, "w", encoding="utf-8", newline="\n") as f:
                for k, t in zip(keep, iter_text(args.slices / c / f"{split}.txt"), strict=True):
                    if k:
                        f.write(t + "\n")

    layout = {
        "slices": str(args.slices),
        "source": manifest.get("source"),
        "acknowledgement": manifest.get("acknowledgement"),
        "arms": {name: split for name, split in args.arm},
        "languages": {c: lang_map[c] for c in codes},
        "variants": variants,
        "files": "train.txt = arm slice; test.txt/test_ids.txt = slicer test; dev.txt/dev_ids.txt = slicer valid",
        "item_id": "<document id>#<source row of the N-way corpus>, identical in every language",
        "checks": summary,
        "splits": {s: {lang_map[c]: manifest["splits"][s][c] for c in codes} for s in manifest["splits"]},
    }
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "layout.json", "w", encoding="utf-8") as f:
        json.dump(layout, f, indent=2, ensure_ascii=False)
    print(f"wrote {len(args.arm)} arms x ({len(codes)} languages + {len(variants)} variants) under {args.out}; checks passed "
          f"(test {summary['lines']['test']:,} lines, dev {summary['lines']['valid']:,})", file=sys.stderr)


if __name__ == "__main__":
    main()
