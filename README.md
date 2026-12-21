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

## Architectures

`model.arch` in a config picks the decoder; both exist in MLX and PyTorch with matching parameter names.

- `gpt2` (main, every arm): pre-LayerNorm, GELU MLP, learned absolute positions, tied embeddings.
- `llama` (robustness, brief §10): RMSNorm, SwiGLU, rotary position embeddings, no biases, tied
  embeddings, same width, depth, heads and init. The SwiGLU width is set so the model has the same
  parameter count as the GPT-2 of the same config outside the embeddings (516 for the Bible config);
  the only parameters it lacks are GPT-2's position table. `configs/robustness_llama.yaml` extends
  `configs/bible.yaml` (`base:` key), so it inherits the frozen Bible recipe. Its 12 languages
  (one seed, BPE) are in `data/bible/robustness12.csv`:

  ```bash
  gh workflow run train-matrix.yml -f arm=bible-llama -f langs=@data/bible/robustness12.csv:lang \
    -f config=configs/robustness_llama.yaml -f tokenizers=bpe -f seeds=0
  ```

## Quick start

```bash
pip install -e ".[dev,mlx]"     # or ".[dev,torch]" for the PyTorch fallback
pytest -q
python scripts/smoke.py          # tiny end-to-end run on a toy corpus
```

## Reproduce

One command per arm, from a fresh clone. Each stage skips work that is already done, so it can be re-run
after an interruption, and `--print` shows the commands without running them.

```bash
pip install -e ".[dev,torch]"
python scripts/reproduce.py --smoke               # ~1 minute: toy corpus -> train -> release staging -> anonymous mirror
python scripts/reproduce.py --arm bible           # Bible arm: data -> 50 languages x 2 tokenizers x 3 seeds -> figures -> release dry run
python scripts/reproduce.py --from-results DIR    # rebuild the figures from the released results dataset
```

The full Bible arm is about 300 CPU-hours run one after another; `.github/workflows/train-matrix.yml` runs the
same commands in parallel on GitHub runners.

## Release

Models and metrics go to Hugging Face, the code stays here, and training text is never redistributed (scripts
rebuild it). Model weights are published only where the training text's license allows it: 36 of the 50 Bible
languages today; the other 14 get metrics only. See [`release/`](release/README.md) for the license notes per
source, the licensing checklist, the upload script (dry run by default) and the anonymous-mirror plan for
double-blind review.

## Terms used

- **BPE (byte-pair encoding):** a subword tokenizer that merges frequent symbol pairs; here trained per language with a 4,096-token vocabulary for the Bible arm.
- **Byte-level tokenizer:** the 256 raw UTF-8 bytes as the vocabulary; the control condition.
- **Verse surprisal:** total bits the model needs to encode one held-out verse, the primary metric. It is comparable across languages and tokenizers because the content is identical.
- **MLX:** Apple's array framework for machine learning on Apple silicon (also runs on Linux CPU).

## License

Code: MIT. Data licenses follow each source (see [`release/LICENSES.md`](release/LICENSES.md)).
