"""Score text with a language's Goldfish model and write naturalness covariates.

Input is one text per line (a Bible verse, a UN or OpenSubtitles line, a synthetic document with
newlines escaped). Two ways to point at it:

    # any files
    python scripts/naturalness/score_naturalness.py --lang deu --input some.txt --out results/naturalness/x/deu

    # a data directory that follows the Bible data contract (<dir>/<lang>/{train,test}.txt):
    # scores the test split (identical content across languages) plus a train sample
    python scripts/naturalness/score_naturalness.py --lang deu --data-dir data/processed/bible \
        --out results/naturalness/bible/deu

Writes ``<out>/scores.jsonl`` (one record per text), ``<out>/reference_scores.jsonl`` and
``<out>/summary.json``. The reference is length-matched FineWeb-2 text for the language (``--reference
none`` to skip, or a file of native text, one per line).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import subprocess
import time
from pathlib import Path

from scdg.naturalness.goldfish import MODEL_TABLE, GoldfishScorer, load_model_table
from scdg.naturalness.reference import length_matched_sample, stream_reference_pool
from scdg.naturalness.scoring import score_texts
from scdg.naturalness.summary import summarize_scores


def read_texts(paths, limit: int | None, seed: int) -> list[str]:
    texts = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            texts.extend(line.rstrip("\n") for line in f)
    texts = [t for t in texts if t.strip()]
    if limit and len(texts) > limit:
        texts = random.Random(seed).sample(texts, limit)
    return texts


PREREG_TAG = "prereg-v1"


def tag_exists(tag: str = PREREG_TAG) -> bool:
    r = subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], capture_output=True)
    return r.returncode == 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", required=True, help="study language code (typology/config/languages.csv)")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--input", nargs="+", help="text files, one text per line")
    src.add_argument("--data-dir", help="directory with <lang>/{train,<split>}.txt")
    ap.add_argument("--split", default="test", choices=["test", "dev"],
                    help="held-out split scored in --data-dir mode; test needs the prereg-v1 tag")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", help="override the Goldfish model id from configs/goldfish_models.csv")
    ap.add_argument("--table", default=str(MODEL_TABLE))
    ap.add_argument("--max-texts", type=int, default=2000, help="cap per input source (random sample)")
    ap.add_argument("--train-sample", type=int, default=1000, help="train lines to add in --data-dir mode")
    ap.add_argument("--reference", default="fineweb2", help="fineweb2 | none | path to a native-text file")
    ap.add_argument("--ref-config", help="override the FineWeb-2 config (e.g. deu_Latn)")
    ap.add_argument("--n-ref", type=int, default=2000)
    ap.add_argument("--ref-docs", type=int, default=3000, help="FineWeb-2 documents to stream")
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    row = {}
    if Path(args.table).exists():
        row = load_model_table(args.table).get(args.lang, {})
    model_id = args.model or row.get("model_id")
    if not model_id:
        print(f"{args.lang}: no Goldfish model; writing an empty summary", file=sys.stderr)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "summary.json").write_text(json.dumps({"lang": args.lang, "model_id": None}, indent=2) + "\n")
        return 0

    sources: list[tuple[str, list[str]]] = []
    if args.input:
        sources.append(("input", read_texts(args.input, args.max_texts, args.seed)))
    else:
        d = Path(args.data_dir) / args.lang
        if args.split == "test" and not tag_exists():
            # prereg section 3: no run scores the held-out test books before the freeze tag
            print(f"refusing to score test books: git tag {PREREG_TAG} not found; use --split dev", file=sys.stderr)
            return 2
        sources.append((args.split, read_texts([d / f"{args.split}.txt"], args.max_texts, args.seed)))
        if args.train_sample and (d / "train.txt").exists():
            sources.append(("train", read_texts([d / "train.txt"], args.train_sample, args.seed)))

    t0 = time.time()
    scorer = GoldfishScorer(model_id, revision=None if args.model else (row.get("revision") or None), device=args.device)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {"lang": args.lang, "model_id": model_id, "revision": row.get("revision") if not args.model else None}
    all_scores = []
    with open(out / "scores.jsonl", "w", encoding="utf-8") as f:
        for name, texts in sources:
            scores = score_texts(scorer, texts, batch_size=args.batch_size)
            all_scores.extend(scores)
            summary[name] = summarize_scores(scores)
            for i, (t, s) in enumerate(zip(texts, scores)):
                f.write(json.dumps({"source": name, "i": i, **s.as_dict()}) + "\n")

    ref_texts: list[str] = []
    if args.reference == "fineweb2":
        cfg = args.ref_config or row.get("ref_config")
        if cfg:
            pool = stream_reference_pool(cfg, max_docs=args.ref_docs)
            summary["ref_source"] = f"fineweb2:{cfg}"
            lengths = [len(t.encode("utf-8")) for _, ts in sources for t in ts]
            ref_texts = length_matched_sample(lengths, pool, args.n_ref, seed=args.seed)
        else:
            summary["ref_source"] = None
    elif args.reference != "none":
        lengths = [len(t.encode("utf-8")) for _, ts in sources for t in ts]
        ref_texts = length_matched_sample(lengths, read_texts([args.reference], None, args.seed), args.n_ref, seed=args.seed)
        summary["ref_source"] = args.reference
    ref_scores = None
    if ref_texts:
        ref_scores = score_texts(scorer, ref_texts, batch_size=args.batch_size)
        with open(out / "reference_scores.jsonl", "w", encoding="utf-8") as f:
            for i, s in enumerate(ref_scores):
                f.write(json.dumps({"source": "reference", "i": i, **s.as_dict()}) + "\n")
    summary["all"] = summarize_scores(all_scores, ref_scores)
    summary["seconds"] = round(time.time() - t0, 1)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    a = summary["all"]
    print(f"{args.lang}: bpb={a['bpb']:.3f} ref={a.get('ref_bpb', float('nan')):.3f} "
          f"gap={a.get('gap_bpb', float('nan')):+.3f} ({summary['seconds']}s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
