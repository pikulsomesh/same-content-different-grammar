# Same Content, Different Grammar

Which human languages do small language models (LMs) learn fastest when the *content* is held identical?

This repository holds the code for an independent study that trains small monolingual GPT-2 models
(about 1–10 million parameters) from scratch in 50 typologically diverse languages under one identical
recipe. Phase 1 uses human-translated parallel text (the eBible corpus and the United Nations Parallel
Corpus); a pre-registered decision gate decides whether a synthetic, content-identical corpus is needed.
Controlled single-feature changes to the same corpus ("counterfactual" variants) give the causal results.

## Layout

| Path | What lives there |
| --- | --- |
| `src/scdg/` | Python package: model (MLX, with a PyTorch fallback), tokenizers, training loop, evaluation |
| `configs/` | Frozen run recipes (one YAML per arm) |
| `data/` | Data scripts and small committed metadata (language table, eBible selection, splits). Raw corpora are never committed |
| `prereg/` | Pre-registration: hypotheses H1–H4 and decision-gate thresholds G1–G3, committed with a timestamp before training |
| `typology/` | WALS / Grambank / URIEL feature tables for the 50 languages |
| `counterfactual/` | Deterministic single-feature transforms (word order, gender, case, pro-drop, script) |
| `scripts/` | Command-line entry points |
| `results/` | Per-run metrics (small JSON/CSV only); every figure rebuilds from here |
| `tests/` | Unit tests and the CI smoke run |
| `.github/workflows/` | CI and the Bible-arm training matrix |

## Quick start

```bash
pip install -e ".[dev,mlx]"     # or ".[dev,torch]" for the PyTorch fallback
pytest -q
python scripts/smoke.py          # tiny end-to-end run on a toy corpus
```

## Terms used

- **BPE (byte-pair encoding):** a subword tokenizer that merges frequent symbol pairs; here trained per language with a 4,096-token vocabulary for the Bible arm.
- **Byte-level tokenizer:** the 256 raw UTF-8 bytes as the vocabulary; the control condition.
- **Verse surprisal:** total bits the model needs to encode one held-out verse, the primary metric. It is comparable across languages and tokenizers because the content is identical.
- **MLX:** Apple's array framework for machine learning on Apple silicon (also runs on Linux CPU).

## License

Code: MIT. Data licenses follow each source (see `data/README.md`).
