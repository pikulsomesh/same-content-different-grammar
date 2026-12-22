"""Command line: ``python -m scdg.analysis {build,fake,replicate,verse-meta,power}``."""

from __future__ import annotations

import argparse
import json
import sys


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m scdg.analysis", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="rebuild every table, gate check, regression and figure")
    b.add_argument("--results", default="results", help="results root (<arm>/<lang>/<tokenizer>/seed<k>.jsonl)")
    b.add_argument("--languages", default="auto",
                   help="language table CSV, or 'auto' to build it from typology/data/features_coded.csv and "
                        "data/bible/selection.csv")
    b.add_argument("--out", default="build/analysis", help="output directory")
    b.add_argument("--arm", default="bible", help="primary arm")
    b.add_argument("--tokenizer", default="bpe", help="primary tokenizer")
    b.add_argument("--n-boot", type=int, default=2000,
                   help="bootstrap draws (registered value 2000; lower only for quick checks)")
    b.add_argument("--byte-premium", choices=["published", "corpus"], default="published",
                   help="with --languages auto: Arnett et al. (2024) values, or ours from data/bible/covariates.csv")
    b.add_argument("--verse-meta", default=None,
                   help="verse metadata CSV (verse_id, proper_noun_density) for the exploratory verse analysis; "
                        "default: build/verse_meta.csv, else data/bible/verse_meta.csv, if present")
    b.add_argument("--no-figures", action="store_true")
    b.add_argument("--no-confirmatory", action="store_true", help="skip the R models")

    f = sub.add_parser("fake", help="write a synthetic results tree with known effects")
    f.add_argument("--out", default="build/fake/results", help="results root; languages.csv and truth.json go to its parent")
    f.add_argument("--items", type=int, default=300)
    f.add_argument("--seeds", type=int, default=3)
    f.add_argument("--cf-seeds", type=int, default=5)
    f.add_argument("--checkpoints", type=int, default=20)
    f.add_argument("--langs", default=None, help="comma-separated subset of language codes")
    f.add_argument("--seed", type=int, default=0)

    vm = sub.add_parser("verse-meta", help="proper-noun density per verse from the English text (exploratory verse "
                                           "analysis). For --split test, run only after the pre-registration freeze")
    vm.add_argument("--data", default="data/processed/bible/eng", help="language dir with <split>.txt, <split>_ids.txt")
    vm.add_argument("--split", default="test", choices=["test", "dev"])
    vm.add_argument("--out", default="build/verse_meta.csv")

    rp = sub.add_parser("replicate", help="Bible vs synthetic arm: the prereg section 2 agreement rule for H1-H4")
    rp.add_argument("--primary", default="build/analysis", help="Bible-arm build (python scripts/analyze.py)")
    rp.add_argument("--replication", default="build/analysis-synth",
                    help="synthetic-arm build (python scripts/analyze.py --arm synth --out build/analysis-synth); "
                         "a missing directory reports every verdict as Bible-only and provisional")
    rp.add_argument("--out", default=None, help="where replication.md/.json go (default: --primary)")

    pw = sub.add_parser("power", help="simulate H1/H2 verdict rates on the real language sample")
    pw.add_argument("--repo", default=".")
    pw.add_argument("--out", default="build/power/power.json")
    pw.add_argument("--n-sim", type=int, default=500)
    pw.add_argument("--seed", type=int, default=20261221)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if a.cmd == "power":
        from pathlib import Path

        from .rstats import power_markdown, run_power

        res = run_power(Path(a.repo), Path(a.out), n_sim=a.n_sim, seed=a.seed)
        md = power_markdown(res)
        Path(a.out).with_suffix(".md").write_text(md + "\n")
        print(md)
        return 0
    if a.cmd == "replicate":
        from pathlib import Path

        from .replication import compare

        rep = Path(a.replication) if a.replication and (Path(a.replication) / "summary.json").exists() else None
        res = compare(a.primary, rep, a.out)
        print((Path(a.out or a.primary) / "replication.md").read_text())
        return 0
    if a.cmd == "verse-meta":
        from .verses import build_verse_meta

        df = build_verse_meta(a.data, a.out, a.split)
        print(f"{len(df)} verses -> {a.out}")
        return 0
    if a.cmd == "build":
        from .pipeline import run

        s = run(a.results, a.languages, a.out, a.arm, a.tokenizer, n_boot=a.n_boot, make_figures=not a.no_figures,
                confirmatory=not a.no_confirmatory, byte_premium=a.byte_premium, verse_meta=a.verse_meta)
        conf = s["confirmatory"] or {}
        verdicts = {h: (conf.get(h) or {}).get("verdict") for h in ("H1", "H1b", "H2", "H2b", "H3", "H4")} \
            if conf.get("status") == "ok" else conf.get("status")
        print(json.dumps({"gate": s["gates"]["decision"], "hypotheses": verdicts, "seconds": s["seconds"]}, indent=2))
        print(f"report: {a.out}/report.md")
    else:
        from pathlib import Path

        from .fake import generate

        generate(a.out, n_items=a.items, seeds=a.seeds, cf_seeds=a.cf_seeds, n_checkpoints=a.checkpoints,
                 langs=a.langs.split(",") if a.langs else None, seed=a.seed)
        print(f"fake results: {a.out}; language table: {Path(a.out).parent / 'languages.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
