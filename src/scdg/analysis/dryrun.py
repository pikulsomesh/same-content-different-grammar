"""End-to-end dry run: fake outputs for every run in ``configs/expected_runs.yaml``, in the exact files the
real writers produce, so the whole pipeline (collector checks, progress page, analysis, R models, n-gram
comparisons, figures) can be exercised before any real result exists.

Unlike :mod:`scdg.analysis.fake` (a compact synthetic design with known effects, used by the unit
tests), this module follows the *real* run list and the *real* writers field for field:

- neural runs (:func:`scdg.train.run`): ``meta.json`` with every trainer field, ``curve.jsonl`` with the
  trainer's evaluation schedule (step 0, every ``round(0.05 * total_steps)`` steps, and the final step),
  ``dev_bits_total`` (``null`` when the data directory has no dev split) and ``verse_bits`` at every evaluation,
  and ``verse_bits.tsv`` with 4-decimal bits;
- n-gram runs (:func:`scdg.ngram.run`): two evaluations (step 0 = uniform, step 1 = trained model),
  ``total_steps = 1``, no dev fields;
- held-out ids in the real formats: Bible ``"GAL 1:1"`` (8 test books, 685 units), UN line numbers
  (no ``test_ids.txt`` in the UN layout), OpenSubtitles ``"<movie>#<row>"``, synthetic documents ``"doc_000123"``
  (spec ids, ~10% of ~1,300 kept specs; ``scdg.synth.phase2`` assemble).

Nothing here is data. Every number is drawn from a simple generative model; the output must never be
written under ``results/``.

    python scripts/dry_run.py --out /tmp/dryrun     # fake runs, format check, progress table, full analysis
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

# Bible split (prereg PR 12): 685 test units in 8 books; dev books are in training-side data only.
BIBLE_TEST_BOOKS = {"GAL": 149, "EPH": 155, "PHP": 104, "COL": 95, "1TH": 89, "2TH": 47, "JAS": 108, "1PE": 105}
BIBLE_N_TEST = 673  # after the Zulu duplicate-chapter fix (PR 64); 685 before
BIBLE_N_DEV = 235
BIBLE_N_TRAIN = 6823 - BIBLE_N_TEST - BIBLE_N_DEV
UN_N_TEST = 12_000
OS_N_TEST = 25_000
# Synthetic arm (docs/synthetic-g3-plan.md, mock assembly of 1,500 specs): train 1,298, dev 60, test 142 documents,
# each a multi-sentence document (~700 English bytes on average, up to 6,000 bytes in any language).
SYNTH_N_TEST, SYNTH_N_DEV, SYNTH_N_TRAIN = 142, 60, 1298
BIBLE_BATCH = 32


def _rng(*parts) -> np.random.Generator:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def bible_ids(n: int = BIBLE_N_TEST) -> list[str]:
    """Unit ids as prepare_bible.py writes them (``BOOK c:v``), ``n`` of them across the test books."""
    ids = []
    for book, nv in BIBLE_TEST_BOOKS.items():
        for i in range(nv):
            ids.append(f"{book} {1 + i // 25}:{1 + i % 25}")
    step = len(ids) / n
    return [ids[int(i * step)] for i in range(n)]


def heldout(arm: str, items: dict[str, int] | None = None) -> tuple[list[str], np.ndarray]:
    """Held-out ids and English content bytes per item for an arm (shared by every language of the arm)."""
    items = items or {}
    if arm.startswith("un-"):
        n = items.get("un", UN_N_TEST)
        ids = [str(i) for i in range(n)]
        mu = math.log(150)
    elif arm.startswith("os-"):
        n = items.get("os", OS_N_TEST)
        ids = [f"{1000000 + i // 400}#{i}" for i in range(n)]
        mu = math.log(35)
    elif arm.startswith("synth"):
        n = items.get("synth", SYNTH_N_TEST)
        ids = [f"doc_{7 * i + 3:06d}" for i in range(n)]
        mu = math.log(700)
    else:
        n = items.get("bible", BIBLE_N_TEST)
        ids = bible_ids(n)
        mu = math.log(130)
    content = np.exp(_rng("content", arm.split("-")[0]).normal(mu, 0.45, n))
    return ids, content


def eval_steps(total_steps: int, eval_every_frac: float = 0.05) -> list[int]:
    """The trainer's evaluation schedule (scdg.train.run)."""
    every = max(1, int(round(eval_every_frac * total_steps)))
    return sorted(set([0, *range(every, total_steps, every), total_steps]))


def _lang_effect(base: str) -> tuple[float, float]:
    r = _rng("lang", base)
    return float(r.normal(0, 0.08)), float(np.exp(r.normal(0, 0.15)))  # log bits/byte shift, curve tau multiplier


def _byte_premium(base: str) -> float:
    if base.startswith("eng"):
        return 1.0
    return float(np.exp(_rng("bp", base).normal(0.35, 0.3)))


def _variant_shift(lang: str) -> tuple[float, float]:
    if "-cf-" not in lang and "__" not in lang:
        return 0.0, 1.0
    v = lang.split("-cf-")[-1].split("__")[-1]
    if v == "identity":
        return 0.01, 1.0
    if v == "localshuffle":
        return 0.25, 1.4
    r = _rng("variant", lang)
    return float(r.normal(0.02, 0.02)), float(np.exp(r.normal(0.1, 0.08)))


def _arm_shift(arm: str) -> float:
    return {"un-50mb": -0.3, "un-500mb": -0.6, "os-smax": -0.4, "bible-llama": -0.02, "synth": -0.15}.get(arm, 0.0)


def write_neural_run(out: Path, arm: str, lang: str, tok: str, seed: int, has_dev: bool,
                     items: dict[str, int] | None = None) -> None:
    from .schema import split_lang

    base, _ = split_lang(lang)
    base = base.split("-")[0] if base.endswith("-latn") else base
    ids, content = heldout(arm, items)
    n = len(ids)
    bp = _byte_premium(base)
    l_eff, tau_l = _lang_effect(base)
    v_eff, tau_v = _variant_shift(lang)
    r = _rng("run", arm, lang, tok, seed)
    log_bpb = math.log(2.0) + 0.3 * math.log(bp) + l_eff + v_eff + _arm_shift(arm) + (0.06 if tok == "byte" else 0) \
        + r.normal(0, 0.008)
    verse_noise = _rng("verse", arm.split("-")[0], base).normal(0, 0.12, n)
    nbytes = np.maximum(1, np.round(content * bp)).astype(int)
    final = nbytes * np.exp(log_bpb + verse_noise + r.normal(0, 0.02, n))
    tokens = np.maximum(1, np.round(nbytes / (3.2 if tok == "bpe" else 1.0))).astype(int)
    vocab = 256 + 1 if tok == "byte" else (8192 if arm[:3] in ("un-", "os-") else 4096)
    init = (tokens + 1) * math.log2(vocab) * 1.02

    is_scale = arm[:3] in ("un-", "os-")
    is_synth = arm.startswith("synth")
    n_train = {"un-5mb": 33_000, "un-50mb": 330_000, "un-500mb": 3_300_000, "os-5mb": 140_000,
               "os-smax": 420_000}.get(arm, SYNTH_N_TRAIN if is_synth else BIBLE_N_TRAIN)
    steps_per_epoch = math.ceil(n_train / BIBLE_BATCH)
    epochs = 2 if arm == "un-500mb" else (10 if is_scale else 40)  # prereg §3 budgets
    total = steps_per_epoch * epochs
    sched = eval_steps(total)
    # Learning speed varies by verse (shared across seeds and variants of a language) and a little by run, so the
    # per-verse normalized learning-curve area is not constant within a run (H4's verse-level speed model needs that).
    verse_speed = _rng("speed", arm.split("-")[0], base).normal(0, 0.25, n)
    tau = 0.1 * tau_l * tau_v * (1.3 if tok == "byte" else 1.0) * np.exp(verse_speed + r.normal(0, 0.05, n))
    dev_n = n // 2 if is_scale else (SYNTH_N_DEV if is_synth else BIBLE_N_DEV)
    out.mkdir(parents=True, exist_ok=True)
    meta = {
        "language": lang, "tokenizer": tok, "seed": seed, "backend": "torch", "device": "cpu",
        "eval_split": "test", "dev_verses": dev_n if has_dev else 0, "dev_bytes": int(dev_n * 140) if has_dev else 0,
        "params": (12_500_000 if is_scale else 2_800_000) if tok == "bpe" else 2_000_000,
        "vocab_size": vocab, "train_verses": n_train, "test_verses": n,
        "train_tokens": int(n_train * tokens.mean()), "train_bytes": int(n_train * nbytes.mean()),
        "test_tokens": int(tokens.sum()), "test_bytes": int(nbytes.sum()),
        "block_size": 512 if is_scale else (6144 if tok == "byte" else 1024), "allow_truncation": False,
        "truncated_train": 0, "truncated_test": 0, "truncated_dev": 0, "steps_per_epoch": steps_per_epoch, "total_steps": total,
        "config": {"dryrun": True}, "code_version": "0.1.0", "git_sha": "dryrun", "python": "3.12.0",
        "machine": "x86_64",
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    with open(out / "curve.jsonl", "w") as f:
        for st in sched:
            frac = st / total
            bits = init if st == 0 else final * (1 + 3.0 * np.exp(-frac / tau))
            bits = np.round(bits, 3)
            dev = float(bits.sum() * dev_n / n * (1 + 0.05 * max(0.0, frac - 0.8))) if has_dev else None
            rec = {
                "step": st, "epoch": st / steps_per_epoch, "verses_seen": st * BIBLE_BATCH,
                "train_loss": None if st == 0 else float(2.0 + 3.0 * np.exp(-frac / tau).mean()),
                "test_bits_total": float(bits.sum()), "test_bits_per_verse": float(bits.mean()),
                "test_bits_per_byte": float(bits.sum() / max(1, nbytes.sum())),
                "dev_bits_total": dev, "dev_bits_per_verse": dev / dev_n if dev is not None else None,
                "elapsed_s": 1.5 * st, "verse_bits": [float(b) for b in bits],
            }
            f.write(json.dumps(rec) + "\n")
    with open(out / "verse_bits.tsv", "w") as f:
        f.write("verse_id\tbits\ttokens\tbytes\n")
        last = np.round(final * (1 + 3.0 * np.exp(-1 / tau)), 3)
        for vid, b, t, nb in zip(ids, last, tokens, nbytes):
            f.write(f"{vid}\t{b:.4f}\t{t}\t{nb}\n")


def write_ngram_run(out: Path, arm: str, lang: str, items: dict[str, int] | None = None) -> None:
    unit = "char" if arm.startswith("bible-ngram-char") else "byte"
    ids, content = heldout("bible", items)
    base = lang.split("-cf-")[0]
    bp = _byte_premium(base)
    l_eff, _ = _lang_effect(base)
    nbytes = np.maximum(1, np.round(content * bp)).astype(int)
    noise = _rng("verse", "bible", base).normal(0, 0.12, len(ids))
    bits = np.round(nbytes * np.exp(math.log(2.0) + 0.3 * math.log(bp) + l_eff + 0.4 + noise), 3)
    uniform = (nbytes + 1) * math.log2(257)
    nsym = nbytes + 1
    out.mkdir(parents=True, exist_ok=True)
    meta = {"model": f"kneser-ney-{unit}-5gram", "smoothing": "interpolated modified Kneser-Ney", "order": 5,
            "lang": lang, "data": f"data/processed/bible/{lang}", "eval_split": "test", "unit": unit, "vocab": 257,
            "total_steps": 1, "params": 1_500_000, "train_tokens": 900_000, "train_verses": BIBLE_N_TRAIN,
            "test_verses": len(ids), "test_bytes": int(nbytes.sum()), "discounts": {}, "git_sha": None}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    with open(out / "curve.jsonl", "w") as f:
        for step, b in ((0, uniform), (1, bits)):
            f.write(json.dumps({"step": step, "test_bits_total": float(sum(b)), "test_bits_per_verse": float(np.mean(b)),
                                "test_bits_per_byte": float(sum(b) / nbytes.sum()),
                                "verse_bits": [round(float(x), 3) for x in b]}) + "\n")
    with open(out / "verse_bits.tsv", "w") as f:
        f.write("verse_id\tbits\ttokens\tbytes\n")
        for vid, b, ns, nb in zip(ids, bits, nsym, nbytes):
            f.write(f"{vid}\t{b:.4f}\t{ns}\t{nb}\n")


def has_dev_split(arm: str, lang: str) -> bool:
    """Whether the run's data directory has dev.txt (every Bible, counterfactual, UN and OpenSubtitles layout has
    one; a run without it logs ``dev_bits_total: null``)."""
    return True


def generate(out: str | Path, repo: str | Path = ".", manifest: str = "configs/expected_runs.yaml",
             include_later: bool = True, items: dict[str, int] | None = None) -> list[tuple]:
    """Write one fake run for every expected run under ``out`` (never ``results/``). Returns the run keys."""
    repo = Path(repo).resolve()
    out = Path(out).resolve()
    if out == repo / "results" or (repo / "results") in out.parents:
        raise SystemExit(f"refusing to write fake runs under {repo / 'results'}")
    sys.path.insert(0, str(repo / "scripts"))
    import progress  # scripts/progress.py

    keys = []
    for g in progress.load_groups(repo / manifest, repo):
        if g.later and not include_later:
            continue
        keys += g.keys
    keys = sorted(set(keys))
    for arm, lang, tok, seed in keys:
        d = out / arm / lang / tok / f"seed{seed}"
        if arm.startswith("bible-ngram"):
            write_ngram_run(d, arm, lang, items)
        else:
            write_neural_run(d, arm, lang, tok, seed, has_dev_split(arm, lang), items)
    return keys
