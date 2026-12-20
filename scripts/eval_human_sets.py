#!/usr/bin/env python3
"""Evaluate one model (one language, one checkpoint) on every human-written set that covers it.

    python scripts/eval_human_sets.py --lang hin --scorer mypkg.models:load_scorer \
        --scorer-arg runs/bible/hin/bpe/seed0/step2000 --step 2000 \
        --out results/bible/hin/bpe/seed0.eval.jsonl

``--scorer`` names a factory ``module:function``; it is called with ``--scorer-arg`` and must
return an object with ``surprisal_bits(texts, contexts=None)`` (see scdg.evaldata.scoring).
For MASSIVE intent accuracy, the object may also offer ``featurize(texts) -> 2-D array``.
One JSON line is appended per dataset. Per-item scores go to ``--per-item-dir`` if given.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.evaldata import DATASETS, belebele, flores, massive, multiblimp, scoring, xm3600  # noqa: E402
from scdg.evaldata.languages import select  # noqa: E402


def load_factory(spec: str):
    mod, fn = spec.split(":")
    return getattr(importlib.import_module(mod), fn)


def run(scorer, iso: str, processed: Path, datasets) -> list[dict]:
    lang = select([iso])[0]
    out = []
    for d in datasets:
        if not lang.code(d):
            continue
        path = processed / d / f"{iso}.jsonl"
        if not path.exists():
            print(f"[{d}] {iso}: not prepared ({path}); run scripts/fetch_eval_data.py", file=sys.stderr)
            continue
        t0 = time.time()
        if d == "flores_plus":
            res = scoring.parallel_surprisal(scorer, flores.load(processed, iso, "devtest"))
            res["split"] = "devtest"
        elif d == "massive":
            res = scoring.parallel_surprisal(scorer, massive.load(processed, iso, "test"))
            res["split"] = "test"
            if hasattr(scorer, "featurize"):
                res["intent"] = scoring.nearest_centroid_intent(
                    scorer.featurize, massive.load(processed, iso, "train"), massive.load(processed, iso, "test"))
        elif d == "xm3600":
            res = scoring.caption_surprisal(scorer, xm3600.load(processed, iso))
        elif d == "belebele":
            res = scoring.multiple_choice(scorer, belebele.load(processed, iso))
        elif d == "multiblimp":
            res = scoring.minimal_pairs(scorer, multiblimp.load(processed, iso))
        res.update({"dataset": d, "dataset_code": lang.code(d), "lang": iso, "seconds": round(time.time() - t0, 2)})
        out.append(res)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", required=True, help="ISO 639-3 code of the model's language")
    ap.add_argument("--scorer", required=True, help="factory as module:function")
    ap.add_argument("--scorer-arg", default=None)
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=DATASETS)
    ap.add_argument("--processed-dir", type=Path, default=ROOT / "data" / "processed" / "eval")
    ap.add_argument("--step", type=int, default=None, help="checkpoint step, copied into each record")
    ap.add_argument("--tag", default=None, help="free-form run label copied into each record")
    ap.add_argument("--out", type=Path, required=True, help="JSONL file to append to")
    ap.add_argument("--per-item-dir", type=Path, default=None)
    a = ap.parse_args(argv)

    factory = load_factory(a.scorer)
    scorer = factory(a.scorer_arg) if a.scorer_arg is not None else factory()
    records = run(scorer, a.lang, a.processed_dir, a.datasets)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "a", encoding="utf-8") as f:
        for r in records:
            per_item = r.pop("per_item", None)
            r.update({"step": a.step, "tag": a.tag})
            if per_item is not None and a.per_item_dir:
                p = a.per_item_dir / f"{r['dataset']}.{a.lang}.step{a.step}.json"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(per_item))
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            summary = {k: r[k] for k in ("total_bits", "acc", "acc_per_byte") if k in r}
            print(f"[{r['dataset']}] {a.lang}: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
