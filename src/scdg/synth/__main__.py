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
CORPUS_CONFIG = concepts.REPO_ROOT / "configs" / "synth_corpus.json"


def _corpus(args) -> int:
    from pathlib import Path

    from .phase2 import Corpus, CorpusConfig

    cfg = CorpusConfig.load(args.config)
    if not args.live:
        cfg.name += "-dryrun"
        cfg.spec_filler = cfg.generator = "mock"
        cfg.byte_ratio_check = False  # mock text is not length-faithful
    step = args.cmd.removeprefix("corpus-")
    c = Corpus(cfg)
    if step == "seeds":
        print(f"{len(c.seeds())} seeds -> {c.dir}")
    elif step == "specs":
        c.specs(args.live)
    elif step == "realize":
        print(json.dumps(c.realize(args.live, args.limit), indent=1))
    elif step == "summary":
        print(json.dumps(c.summary(), indent=1))
    elif step == "assemble":
        m = c.assemble(Path(args.out) if args.out else None)
        print(json.dumps({k: m[k] for k in ("kept", "dropped", "units")}, indent=1))
    elif step == "bench":
        print(json.dumps(_bench(c, args), indent=1))
    elif step == "all":
        if args.live:
            print("corpus-all is for dry runs; run the live steps one by one.", file=sys.stderr)
            return 2
        c.seeds()
        c.specs(False)
        print(json.dumps(c.realize(False), indent=1))
        out = Path(args.out) if args.out else c.dir / "assembled"
        m = c.assemble(out)
        print(json.dumps({k: m[k] for k in ("kept", "dropped", "units")}, indent=1))
    return 0


def _bench(c, args) -> dict:
    """Realize the first --limit specs in one language at each concurrency; report output tokens/s.

    Meant for the Mac Mini's local server (no cost). Rows go to bench_<workers>.jsonl in the run dir.
    """
    import time

    from . import prompts
    from .languages import get as get_lang
    from .providers import make_provider
    from .runner import Runner, job_id

    specs = c._load_specs()[: args.limit or 24]
    lang = get_lang(args.lang)
    out = {}
    for w in [int(x) for x in args.workers.split(",")]:
        path = c.dir / f"bench_{args.lang}_w{w}.jsonl"
        path.unlink(missing_ok=True)
        jobs = [{"job_id": job_id("bench", w, s["id"]), "stage": "realize", "prompt_id": prompts.REALIZE_ID,
                 "messages": prompts.realize_messages(s, lang, c.pool),
                 "meta": {"lang": lang.key, "spec_id": s["id"], "script": lang.script,
                          "sentences": s["length"]["sentences"]}} for s in specs]
        t0 = time.time()
        st = Runner(make_provider(c.ccfg.generator, args.live), path, live=args.live, workers=w, log=c.log).run(jobs)
        dt = max(time.time() - t0, 1e-9)
        out[f"workers={w}"] = {"ok": st.ok, "failed": st.failed, "seconds": round(dt, 1),
                               "tokens_out": st.tokens_out, "tokens_in": st.tokens_in,
                               "out_tokens_per_s": round(st.tokens_out / dt, 1)}
    (c.dir / "bench.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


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

    p = sub.add_parser("phase2-plan", help="gate outcome -> Phase 2 language list (fixed rule)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--outcome", choices=["all_pass", "only_G2_fails", "G1a_or_G3_fails"])
    g.add_argument("--gate-json", help="the analysis' gate output (decision.outcome)")
    p.add_argument("--exclude", nargs="*", default=[], help="languages the bake-off ruled out")

    p = sub.add_parser("phase2-estimate", help="tokens, dollars and Mac Mini days per corpus size")
    p.add_argument("--calibrate", help="realization JSONL (bake-off or corpus) with measured tokens_out")
    p.add_argument("--json", action="store_true")

    for name, hlp in [("seeds", "sample corpus seeds"), ("specs", "fill, validate and dedup specs"),
                      ("realize", "realize every spec in every language, regenerating failed checks"),
                      ("summary", "per-language pass counts, tokens and cost so far"),
                      ("assemble", "write data/processed/synth/<lang>/ (train/dev/test + ids)"),
                      ("bench", "measure generator throughput (output tokens/s) at several concurrencies"),
                      ("all", "dry run of every step with the mock provider ($0)")]:
        p = sub.add_parser(f"corpus-{name}", help=hlp)
        p.add_argument("--config", default=str(CORPUS_CONFIG))
        p.add_argument("--live", action="store_true", help="call the configured providers")
        if name in ("realize", "bench"):
            p.add_argument("--limit", type=int, help="first N specs only")
        if name == "bench":
            p.add_argument("--workers", default="1,4,8")
            p.add_argument("--lang", default="hin")
        if name in ("assemble", "all"):
            p.add_argument("--out", help="output root (default from config: data/processed/synth)")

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
    elif args.cmd == "phase2-plan":
        from .phase2 import outcome_from_gate_file, select_languages

        outcome = args.outcome or outcome_from_gate_file(args.gate_json)
        print(json.dumps(select_languages(outcome, exclude=args.exclude), indent=1))
    elif args.cmd == "phase2-estimate":
        from .phase2 import calibrate, estimate_table, markdown_table

        tps = calibrate(read_jsonl(args.calibrate)) if args.calibrate else None
        rows = estimate_table(tokens_per_sentence=tps)
        print(json.dumps(rows, indent=1) if args.json else markdown_table(rows))
    elif args.cmd.startswith("corpus-"):
        return _corpus(args)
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
