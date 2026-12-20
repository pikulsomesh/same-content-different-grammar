"""Command line: ``python -m scdg.synth <command>`` (or ``python scripts/synth.py``).

Without ``--live`` every model call goes to the offline mock provider and
outputs go to ``runs/synth/bakeoff/<name>-dryrun/``. With ``--live`` the
provider's API key must be set (NVIDIA_API_KEY, AWS_BEARER_TOKEN_BEDROCK).
"""

from __future__ import annotations

import argparse
import json
import sys

from . import concepts
from .bakeoff import Bakeoff, BakeoffConfig
from .concepts import ConceptPool
from .runner import read_jsonl, throughput
from .seeds import sample_seeds
from .spec import validate_spec

DEFAULT_CONFIG = concepts.REPO_ROOT / "configs" / "synth_bakeoff.json"


def _bakeoff(args) -> Bakeoff:
    cfg = BakeoffConfig.load(args.config)
    if not args.live:
        cfg.name += "-dryrun"
    return Bakeoff(cfg)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scdg.synth")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("build-concept-pool", help="download Concepticon and rebuild data/synth/concept_pool.tsv")
    p.add_argument("--min-representation", type=int, default=40)

    p = sub.add_parser("build-name-lists", help="fetch per-language given names from Wikidata")
    p.add_argument("--langs", nargs="*", help="language keys (default: all 50)")
    p.add_argument("--top", type=int, default=100)

    p = sub.add_parser("sample-seeds", help="print N seeds as JSONL")
    p.add_argument("-n", type=int, default=10)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--base-seed", type=int, default=20261220)

    p = sub.add_parser("validate", help="validate specs in a JSONL file")
    p.add_argument("path")

    p = sub.add_parser("throughput", help="output tokens per day per provider for a results JSONL")
    p.add_argument("path")

    for name, hlp in [("seeds", "sample seeds"), ("specs", "fill, validate and dedup specs"),
                      ("realize", "realize specs with one candidate"), ("check", "automatic checks"),
                      ("extract", "round-trip extraction with an OpenAI-compatible extractor"),
                      ("judge", "judge with a provider preset (mock for dry runs)"),
                      ("export-batch", "write Claude batch requests (judge or roundtrip_extract)"),
                      ("ingest-batch", "read Claude batch results"),
                      ("report", "aggregate and apply the selection rule"),
                      ("all", "run every step (dry run unless --live)")]:
        p = sub.add_parser(f"bakeoff-{name}", help=hlp)
        p.add_argument("--config", default=str(DEFAULT_CONFIG))
        p.add_argument("--live", action="store_true", help="call real APIs (needs keys; costs credits)")
        if name == "realize":
            p.add_argument("--candidate", required=True)
            p.add_argument("--limit", type=int)
        if name == "judge":
            p.add_argument("--provider", default="mock")
        if name in ("export-batch", "ingest-batch"):
            p.add_argument("--stage", choices=["judge", "roundtrip_extract"], default="judge")
        if name == "ingest-batch":
            p.add_argument("results")

    args = ap.parse_args(argv)
    if args.cmd == "build-concept-pool":
        pool = concepts.download_and_build(args.min_representation)
        concepts.write_pool(pool)
        print(f"wrote {len(pool)} concepts -> {concepts.DEFAULT_POOL}")
    elif args.cmd == "build-name-lists":
        from . import languages, names

        for k in args.langs or sorted(languages.LANGUAGES):
            try:
                rows = names.fetch_wikidata(languages.get(k).iso639_3)
            except Exception as e:  # noqa: BLE001 - report and continue with the next language
                print(f"{k}: failed ({e})")
                continue
            p = names.write_list(k, rows, args.top)
            print(f"{k}: {sum(r['sex'] == 'female' for r in rows)} female, "
                  f"{sum(r['sex'] == 'male' for r in rows)} male candidates -> {p}")
    elif args.cmd == "sample-seeds":
        for s in sample_seeds(ConceptPool.load(), args.n, args.start, args.base_seed):
            print(json.dumps(s.to_dict()))
    elif args.cmd == "validate":
        pool = ConceptPool.load()
        bad = 0
        for r in read_jsonl(args.path):
            errs = validate_spec(r, pool)
            if errs:
                bad += 1
                print(r.get("id"), errs)
        print(f"{bad} invalid")
        return 1 if bad else 0
    elif args.cmd == "throughput":
        print(json.dumps(throughput(read_jsonl(args.path)), indent=1))
    else:
        b = _bakeoff(args)
        step = args.cmd.removeprefix("bakeoff-")
        if step == "seeds":
            print(f"{len(b.seeds())} seeds -> {b.dir}")
        elif step == "specs":
            b.specs(args.live)
        elif step == "realize":
            b.realize(args.candidate, args.live, args.limit)
        elif step == "check":
            b.check()
        elif step == "extract":
            b.extract(args.live)
        elif step == "judge":
            b.judge_with(args.provider, args.live)
        elif step == "export-batch":
            b.export_batch(args.stage)
        elif step == "ingest-batch":
            print(f"ingested {b.ingest_batch(args.stage, args.results)} rows")
        elif step == "report":
            print(json.dumps(b.report()["decision"], indent=1))
        elif step == "all":
            if args.live:
                print("bakeoff-all is for dry runs; run the live steps one by one.", file=sys.stderr)
                return 2
            b.seeds()
            b.specs(False)
            for c in b.cfg.candidates:
                b.realize(c, False)
            b.check()
            b.cfg.extractor = "mock"
            b.extract(False)
            b.export_batch("judge")
            b.judge_with("mock", False)
            print(json.dumps(b.report()["decision"], indent=1))
            print(f"outputs in {b.dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
