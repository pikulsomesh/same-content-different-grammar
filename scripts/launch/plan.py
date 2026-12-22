"""Expand a run request into a GitHub Actions matrix (one entry per language x tokenizer x seed).

Runs whose final output (``verse_bits.tsv``) is already committed under ``results/`` are skipped,
so a re-dispatch only fills gaps. Prints ``matrix=<json>`` and ``count=<n>`` for ``$GITHUB_OUTPUT``.

Languages are a comma list, ``@<csv>:<column>`` to read them from a committed table, or
``@glob:<pattern>`` for data directories that exist after the corpus build.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

MAX_MATRIX = 256  # GitHub's per-matrix job limit


def parse_langs(spec: str) -> list[str]:
    spec = spec.strip()
    if spec.startswith("@glob:"):
        # data directories that exist after the corpus build, e.g. @glob:data/processed/bible/*-cf-*
        langs = sorted(p.name for p in Path().glob(spec[len("@glob:"):]) if p.is_dir())
        if not langs:
            raise SystemExit(f"no directories match {spec!r}")
        return langs
    if spec.startswith("@"):
        path, _, column = spec[1:].partition(":")
        with open(path, encoding="utf-8", newline="") as f:
            rows = csv.DictReader(f)
            langs = [r[column or "code"].strip() for r in rows]
    else:
        langs = [x.strip() for x in spec.split(",")]
    langs = [x for x in langs if x and not x.startswith("#")]
    if len(set(langs)) != len(langs):
        raise SystemExit(f"duplicate languages in {spec!r}")
    return langs


def plan(arm: str, langs: list[str], tokenizers: list[str], seeds: list[int], results: Path, force: bool):
    runs, skipped = [], 0
    for lang in langs:
        for tok in tokenizers:
            for seed in seeds:
                out = f"results/{arm}/{lang}/{tok}/seed{seed}"
                if not force and (results.parent / out / "verse_bits.tsv").exists():
                    skipped += 1
                    continue
                runs.append({"lang": lang, "tokenizer": tok, "seed": seed, "out": out})
    return runs, skipped


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arm", required=True)
    p.add_argument("--langs", required=True)
    p.add_argument("--tokenizers", default="bpe,byte")
    p.add_argument("--seeds", default="0,1,2")
    p.add_argument("--results", default="results")
    p.add_argument("--force", action="store_true", help="re-run even if results exist")
    p.add_argument("--runs", default="", help="only these runs, 'lang|tokenizer|seed' comma list (chained hops)")
    a = p.parse_args(argv)
    toks = [t.strip() for t in a.tokenizers.split(",") if t.strip()]
    bad = set(toks) - {"bpe", "byte"}
    if bad:
        raise SystemExit(f"unknown tokenizers {sorted(bad)}")
    seeds = [int(s) for s in a.seeds.split(",") if s.strip()]
    runs, skipped = plan(a.arm, parse_langs(a.langs), toks, seeds, Path(a.results), a.force)
    if a.runs.strip():
        only = {tuple(r.strip().split("|")) for r in a.runs.split(",") if r.strip()}
        runs = [r for r in runs if (r["lang"], r["tokenizer"], str(r["seed"])) in only]
    if len(runs) > MAX_MATRIX:
        raise SystemExit(f"{len(runs)} runs exceeds the {MAX_MATRIX}-job matrix limit; dispatch per tokenizer")
    print(f"{len(runs)} runs planned, {skipped} already have results", file=sys.stderr)
    print(f"count={len(runs)}")
    print("matrix=" + json.dumps({"include": runs or [{"lang": "none", "tokenizer": "none", "seed": -1, "out": ""}]}))


if __name__ == "__main__":
    main()
