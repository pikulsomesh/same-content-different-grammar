"""Human-written evaluation sets: FLORES+, Belebele, XM3600, MASSIVE and MultiBLiMP.

Each dataset module has two halves:

* ``prepare(raw_dir, out_dir, langs)`` downloads the official release into ``data/raw/eval/<dataset>/``
  and writes one normalised JSONL file per study language to ``data/processed/eval/<dataset>/<iso>.jsonl``.
* ``load(processed_dir, iso)`` reads that file back as plain dictionaries.

Scoring lives in :mod:`scdg.evaldata.scoring` and only needs an object with a ``surprisal_bits``
method, so it does not depend on the model framework (MLX or PyTorch).

Evaluation text must never enter training data; see ``data/eval/README.md``.
"""

DATASETS = ("flores_plus", "belebele", "xm3600", "massive", "multiblimp")
