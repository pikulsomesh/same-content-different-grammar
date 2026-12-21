"""End-to-end smoke run on the toy corpus: both tokenizers, a few steps, metrics written.

    python scripts/smoke.py [--backend mlx|torch] [--out /tmp/scdg-smoke]
"""

import argparse
import json
import os
import tempfile
from pathlib import Path

from scdg.toy import write_toy_corpus
from scdg.train import main as train_main

ROOT = Path(__file__).resolve().parents[1]

p = argparse.ArgumentParser()
p.add_argument("--backend", default="mlx", choices=["mlx", "torch"])
p.add_argument("--out", default=None)
args = p.parse_args()

out = Path(args.out or tempfile.mkdtemp(prefix="scdg-smoke-"))
dirs = write_toy_corpus(out / "data")
os.environ["SCDG_ALLOW_UNTAGGED_TEST"] = "1"  # toy corpus: the prereg-v1 test-split guard is for real data
for lang, d in dirs.items():
    for tok in ("bpe", "byte"):
        run_dir = out / "results" / lang / tok / "seed0"
        train_main([
            "--data", str(d), "--tokenizer", tok, "--seed", "0", "--lang", lang,
            "--config", str(ROOT / "configs" / "smoke.yaml"), "--backend", args.backend,
            "--out", str(run_dir),
        ])
        curve = [json.loads(l) for l in (run_dir / "curve.jsonl").read_text().splitlines()]
        first, last = curve[0]["test_bits_total"], curve[-1]["test_bits_total"]
        assert last < first, f"{lang}/{tok}: test bits did not fall ({first:.0f} -> {last:.0f})"
        assert (run_dir / "verse_bits.tsv").exists()
        print(f"OK {lang}/{tok}: test bits {first:.0f} -> {last:.0f}")
print(f"smoke run passed; outputs in {out}")
