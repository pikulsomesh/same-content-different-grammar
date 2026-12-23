"""Train one model (one language x tokenizer x seed) and log learning curves.

Primary metric: **verse surprisal**, the total bits needed to encode each held-out verse including
its closing separator. It does not depend on the tokenizer, so it compares across languages, scripts
and tokenizers because the verses carry the same content. Per-token perplexity is not comparable and
is never logged as a headline.

Usage::

    python -m scdg.train --data data/processed/bible/eng --tokenizer bpe --seed 0 \
        --config configs/bible.yaml --out results/bible/eng/bpe/seed0
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

from . import __version__
from .config import apply_tokenizer_context, load_config
from .data import EpochBatcher, encode_docs, eval_batches, eval_rows, load_split, make_batch, make_eval_batch
from .tokenizers import build_tokenizer, load_tokenizer

LN2 = math.log(2.0)


def make_trainer(cfg, seed: int, total_steps: int):
    if cfg.backend == "mlx":
        from .backend_mlx import MLXTrainer

        return MLXTrainer(cfg, seed, total_steps)
    if cfg.backend == "torch":
        from .backend_torch import TorchTrainer

        return TorchTrainer(cfg, seed, total_steps)
    raise ValueError(f"unknown backend {cfg.backend!r}")


def evaluate(trainer, docs, cfg) -> np.ndarray:
    """Bits per document, in the original document order. Every token of every document is scored,
    including documents longer than the context (sliding window, see ``data.eval_rows``)."""
    rows = eval_rows(docs, cfg.model.block_size)
    bits = np.zeros(len(docs), dtype=np.float64)
    for idx, _ in eval_batches([r.inputs for r in rows], cfg.train.eval_batch_size):
        group = [rows[i] for i in idx]
        b = make_eval_batch(group, cfg.model.block_size, cfg.train.length_bucket, pad_id=0)
        np.add.at(bits, [r.doc for r in group], trainer.doc_nats(b) / LN2)
    return bits


def split_sha256(split) -> str:
    """Content hash of a loaded split (ids and texts, in order): runs that must share data can be checked."""
    h = hashlib.sha256()
    for vid, text in zip(split.ids, split.texts):
        h.update(f"{vid}\t{text}\n".encode("utf-8"))
    return h.hexdigest()


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


PREREG_TAG = "prereg-v1"
ALLOW_UNTAGGED_ENV = "SCDG_ALLOW_UNTAGGED_TEST"  # unit tests and smoke runs only; recorded in meta.json


def prereg_tag_present(tag: str = PREREG_TAG) -> bool:
    """True if the pre-registration tag exists locally or on origin (shallow CI checkouts lack tags)."""
    repo = ["git", "-C", str(Path(__file__).resolve().parents[2])]
    try:
        if subprocess.run([*repo, "rev-parse", "-q", "--verify", f"refs/tags/{tag}"],
                          capture_output=True).returncode == 0:
            return True
        r = subprocess.run([*repo, "ls-remote", "--tags", "origin", f"refs/tags/{tag}"],
                           capture_output=True, text=True, timeout=30)
        return r.returncode == 0 and bool(r.stdout.strip())
    except Exception:
        return False


def check_test_split_allowed(eval_split: str) -> bool:
    """The prereg forbids scoring held-out test books before the prereg-v1 tag. Returns whether the
    untagged override was used; raises if the test split is requested without tag or override."""
    if eval_split != "test":
        return False
    if prereg_tag_present():
        return False
    if os.environ.get(ALLOW_UNTAGGED_ENV) == "1":
        return True
    raise SystemExit(
        f"refusing --eval-split test: tag {PREREG_TAG} not found (the pre-registration forbids scoring "
        f"held-out test books before it). Use --eval-split dev for pilots."
    )


def run(args) -> dict:
    overrides = json.loads(args.override) if args.override else {}
    overrides.setdefault("tokenizer", {})["kind"] = args.tokenizer
    if args.backend:
        overrides["backend"] = args.backend
    cfg = apply_tokenizer_context(load_config(args.config, overrides))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    workdir = Path(args.workdir) if args.workdir else out / "_work"

    train = load_split(args.data, "train")
    # Pilots and debugging runs score a dev split carved from the training books: the prereg forbids
    # scoring the held-out test books before it is frozen.
    untagged_test = check_test_split_allowed(args.eval_split)
    test = load_split(args.data, args.eval_split)
    empty = [vid for vid, t in zip(test.ids, test.texts) if not t.strip()]
    if empty:
        # an empty line is a verse missing in this translation; scoring it as just a separator would
        # make the language look easier. The data build must drop such verses in every language.
        raise ValueError(f"{len(empty)} empty {args.eval_split} verses, e.g. {empty[:5]}")
    # Dev books are scored at every checkpoint too (dev_bits_total), for the registered
    # dev-best-checkpoint secondary analysis. Absent dev split -> fields are null.
    dev = None
    if args.eval_split == "dev":
        dev = test
    elif (Path(args.data) / "dev.txt").exists():
        dev = load_split(args.data, "dev")
        empty_dev = [vid for vid, t in zip(dev.ids, dev.texts) if not t.strip()]
        if empty_dev:
            raise ValueError(f"{len(empty_dev)} empty dev verses, e.g. {empty_dev[:5]}")
    if args.limit_train:
        train.texts, train.ids = train.texts[: args.limit_train], train.ids[: args.limit_train]

    tok_path = workdir / "tokenizer.json"
    if tok_path.exists():
        tok = load_tokenizer(tok_path)
    else:
        # BPE sees the training split only, never the held-out books
        tok = build_tokenizer(cfg.tokenizer.kind, train.texts, cfg.tokenizer.vocab_size)
        workdir.mkdir(parents=True, exist_ok=True)
        tok.save(tok_path)
    cfg.model.vocab_size = tok.vocab_size

    train_docs = encode_docs(tok, train.texts)
    test_docs = encode_docs(tok, test.texts)
    dev_docs = test_docs if dev is test else (encode_docs(tok, dev.texts) if dev else None)
    # Each verse is one sequence and is never truncated (prereg section 3): fail before training if
    # any verse is longer than the context, unless truncation is explicitly allowed.
    T = cfg.model.block_size
    too_long = {
        name: [(vid, len(d) - 1) for vid, d in zip(split.ids, docs) if len(d) - 1 > T]
        for name, split, docs in (("train", train, train_docs), (args.eval_split, test, test_docs),
                                  ("dev", dev, dev_docs))
        if docs is not None
    }
    allow_trunc = bool(args.allow_truncation or cfg.train.allow_truncation)
    if any(too_long.values()) and not allow_trunc:
        detail = "; ".join(f"{name}: {len(v)} (longest {max(n for _, n in v)} tokens, e.g. {v[0][0]})"
                           for name, v in too_long.items() if v)
        raise ValueError(
            f"documents longer than block_size {T} ({cfg.tokenizer.kind} tokenizer) would be truncated: "
            f"{detail}. Raise model.block_size / model.byte_block_size, or pass --allow-truncation."
        )
    batcher = EpochBatcher(train_docs, cfg.train.batch_size, seed=args.seed)
    total_steps = args.max_steps or cfg.train.epochs * batcher.steps_per_epoch
    eval_every = max(1, int(round(cfg.train.eval_every_frac * total_steps)))
    eval_steps = sorted(set([0, *range(eval_every, total_steps, eval_every), total_steps]))

    trainer = make_trainer(cfg, args.seed, total_steps)

    cf_stats_p = Path(args.data) / "cf_stats.json"
    cf_lossless = ({k: v for k, v in json.loads(cf_stats_p.read_text()).items() if k.endswith("_lossless")}
                   if cf_stats_p.exists() else None)
    meta = {
        # sha256 of the exact data trained and scored (all seeds and tokenizers of a language must match;
        # the analysis loader checks it, e.g. against counterfactual data rebuilt after a renderer fix)
        "data_sha256": {"train": split_sha256(train), args.eval_split: split_sha256(test),
                        **({"dev": split_sha256(dev)} if dev is not None and dev is not test else {})},
        "cf_lossless": cf_lossless,  # counterfactual build flags (e.g. flexive_lossless; pre-registration PR 103)
        "language": args.lang or Path(args.data).name,
        "tokenizer": cfg.tokenizer.kind,
        "seed": args.seed,
        "backend": trainer.name,
        "device": str(getattr(trainer, "device", trainer.name)),
        "amp": getattr(trainer, "amp", "") or "fp32",
        # how a training step runs the batch (same samples and loss either way; see backend_torch)
        "train_step": getattr(trainer, "step_impl", "padded"),
        "eval_split": args.eval_split,
        "untagged_test_override": untagged_test,
        "dev_verses": len(dev_docs) if dev_docs else 0,
        "dev_bytes": int(sum(len(t.encode("utf-8")) for t in dev.texts)) if dev else 0,
        "params": trainer.num_params(),
        "vocab_size": tok.vocab_size,
        "train_verses": len(train_docs),
        "test_verses": len(test_docs),
        "train_tokens": int(sum(len(d) - 1 for d in train_docs)),
        "train_bytes": int(sum(len(t.encode("utf-8")) for t in train.texts)),
        "test_tokens": int(sum(len(d) - 1 for d in test_docs)),
        "test_bytes": int(sum(len(t.encode("utf-8")) for t in test.texts)),
        "block_size": cfg.model.block_size,  # effective context of this run (byte_block_size for byte runs)
        "allow_truncation": allow_trunc,
        "truncated_train": len(too_long["train"]),
        "truncated_test": len(too_long[args.eval_split]),
        "truncated_dev": len(too_long.get("dev", [])),
        "steps_per_epoch": batcher.steps_per_epoch,
        "total_steps": total_steps,
        "config": cfg.to_dict(),
        "code_version": __version__,
        "git_sha": _git_sha(),
        "python": platform.python_version(),
        "machine": platform.machine(),
    }

    curve_path = out / "curve.jsonl"
    start_step, elapsed_before = 0, 0.0
    ckpt = workdir / "checkpoint"

    def save_ckpt(step):
        # atomic: write a sibling directory, then swap it in, so a crash never leaves a half checkpoint
        tmp, old = workdir / "checkpoint.tmp", workdir / "checkpoint.old"
        shutil.rmtree(tmp, ignore_errors=True)
        trainer.save(tmp, {"step": step, "elapsed": elapsed_before + time.time() - t0})
        if ckpt.exists():
            ckpt.rename(old)
        tmp.rename(ckpt)
        shutil.rmtree(old, ignore_errors=True)

    if (ckpt / "meta.json").exists():
        state = trainer.load(ckpt)
        start_step, elapsed_before = state["step"], state["elapsed"]
        print(f"resumed at step {start_step}/{total_steps}")
        if curve_path.exists():
            # drop evaluations logged after the checkpoint; they are re-logged as training replays
            keep = [l for l in curve_path.read_text().splitlines() if l and json.loads(l)["step"] <= start_step]
            curve_path.write_text("".join(l + "\n" for l in keep))
    else:
        curve_path.unlink(missing_ok=True)
    (out / "meta.json").write_text(json.dumps(meta, indent=1))

    t0 = time.time()
    last_ckpt = t0
    recent = []

    def log_eval(step, final=False):
        bits = evaluate(trainer, test_docs, cfg)
        if dev_docs is None:
            dev_bits = None
        else:
            dev_bits = bits if dev_docs is test_docs else evaluate(trainer, dev_docs, cfg)
        rec = {
            "step": step,
            "epoch": step / batcher.steps_per_epoch,
            "verses_seen": step * cfg.train.batch_size,
            "train_loss": float(np.mean(recent)) if recent else None,
            "test_bits_total": float(bits.sum()),
            "test_bits_per_verse": float(bits.mean()),
            "test_bits_per_byte": float(bits.sum() / max(1, meta["test_bytes"])),
            "dev_bits_total": float(dev_bits.sum()) if dev_bits is not None else None,
            "dev_bits_per_verse": float(dev_bits.mean()) if dev_bits is not None else None,
            "elapsed_s": elapsed_before + time.time() - t0,
            # bits per held-out verse, in verse_bits.tsv order: per-verse learning curves for H4 (prereg section 5)
            "verse_bits": [round(float(b), 3) for b in bits],
        }
        with open(curve_path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)
        recent.clear()
        if final:
            with open(out / "verse_bits.tsv", "w") as f:
                f.write("verse_id\tbits\ttokens\tbytes\n")
                for vid, b, d, t in zip(test.ids, bits, test_docs, test.texts):
                    f.write(f"{vid}\t{b:.4f}\t{len(d) - 1}\t{len(t.encode('utf-8'))}\n")
        return rec

    if start_step == 0:
        log_eval(0)
    rec = None
    for step in range(start_step, total_steps):
        batch = make_batch(batcher.get(step), cfg.model.block_size, cfg.train.length_bucket, pad_id=0)
        loss = trainer.train_step(batch)
        if not math.isfinite(loss):
            raise FloatingPointError(f"non-finite loss at step {step}")
        recent.append(loss)
        done = step + 1
        if done in eval_steps:
            rec = log_eval(done, final=done == total_steps)
        if time.time() - last_ckpt > cfg.train.checkpoint_minutes * 60 and done < total_steps:
            save_ckpt(done)
            last_ckpt = time.time()
    if args.keep_checkpoint:
        save_ckpt(total_steps)
    return rec or {}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", required=True, help="directory with train.txt / test.txt (+ *_ids.txt)")
    p.add_argument("--tokenizer", choices=["bpe", "byte"], required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--config", default=None)
    p.add_argument("--out", required=True, help="results directory for this run")
    p.add_argument("--workdir", default=None, help="tokenizer and checkpoints (default: <out>/_work)")
    p.add_argument("--lang", default=None)
    p.add_argument(
        "--eval-split",
        default="test",
        help="split scored during training (<name>.txt in --data); pilots must use a dev split, not test",
    )
    p.add_argument("--backend", choices=["mlx", "torch"], default=None)
    p.add_argument("--max-steps", type=int, default=None, help="override total steps (smoke runs only)")
    p.add_argument("--limit-train", type=int, default=None, help="use the first N training verses")
    p.add_argument("--override", default=None, help='JSON config overrides, e.g. {"train": {"lr": 3e-4}}')
    p.add_argument("--keep-checkpoint", action="store_true")
    p.add_argument(
        "--allow-truncation",
        action="store_true",
        help="train even if some documents exceed the context (cut in training, sliding window in "
        "evaluation); by default such a run fails before training",
    )
    p.add_argument(
        "--resume",
        action="store_true",
        help="accepted for queue runners; a run always resumes from <workdir>/checkpoint if one exists",
    )
    run(p.parse_args(argv))


if __name__ == "__main__":
    main()
