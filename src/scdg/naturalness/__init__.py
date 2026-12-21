"""Naturalness and translationese checks (brief §8e, §11).

* :mod:`scoring` – model-agnostic surprisal of whole texts (total bits, bits per UTF-8 byte), with a
  sliding window for texts longer than the scorer's context.
* :mod:`goldfish` – load the per-language Goldfish models (Chang et al., 2026) from Hugging Face and
  resolve which checkpoint each study language uses.
* :mod:`reference` – length-matched native reference text (FineWeb-2) so a language's score can be
  read relative to that same model's score on native web text.
* :mod:`summary` – per-language covariates (micro bits per byte, gap and ratio to the reference).
* :mod:`translationese` – translation-vs-native classifier with paired cross-validation and a
  permutation test.

Heavy dependencies (``transformers``, ``datasets``, ``scikit-learn``) are imported lazily; install
them with ``pip install -e ".[naturalness]"``.
"""

from .scoring import TextScore, score_texts, score_token_ids
from .summary import summarize_scores

__all__ = ["TextScore", "score_texts", "score_token_ids", "summarize_scores"]
