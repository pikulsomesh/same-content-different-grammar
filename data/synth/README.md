# Synthetic-corpus metadata

- `concept_pool.tsv`: Concepticon concepts usable in content specs (WOLD meaning list `Haspelmath-2009-1460`,
  Concepticon data v3.5.0, CC BY 4.0; cite List et al., Concepticon, and Haspelmath & Tadmor 2009).
  Rebuild with `python scripts/synth.py build-concept-pool`. See `docs/synthetic-generation.md`.

Generated specs and texts go to `runs/synth/` (git-ignored) and are released on Hugging Face, never committed.
