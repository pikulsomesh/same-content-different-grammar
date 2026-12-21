"""Per-language naturalness covariates from per-text scores."""

from __future__ import annotations

import math
import statistics
from typing import Sequence

from .scoring import TextScore


def _micro_bpb(scores: Sequence[TextScore]) -> float:
    nb = sum(s.n_bytes for s in scores)
    return sum(s.bits for s in scores) / nb if nb else float("nan")


def summarize_scores(
    target: Sequence[TextScore], reference: Sequence[TextScore] | None = None
) -> dict:
    """Summaries of one language's target text, optionally against native reference text.

    * ``bpb`` – total bits / total UTF-8 bytes (micro average; long texts weigh more).
    * ``bpb_median`` – median per-text bits per byte.
    * ``ref_bpb`` – the same model's micro bits per byte on length-matched native text.
    * ``gap_bpb = bpb - ref_bpb`` – how much harder the target is than native text for this
      language's own model; ``ratio_bpb = bpb / ref_bpb``. These are the covariates, because raw
      bits per byte also reflect how good each language's Goldfish model is.
    """
    t = [s for s in target if s.n_bytes]
    out = {
        "n_texts": len(t),
        "n_bytes": sum(s.n_bytes for s in t),
        "bpb": _micro_bpb(t),
        "bpb_median": statistics.median(s.bits_per_byte for s in t) if t else float("nan"),
        "bpc": (sum(s.bits for s in t) / sum(s.n_chars for s in t)) if t else float("nan"),
        "tokens_per_byte": (sum(s.n_tokens for s in t) / sum(s.n_bytes for s in t)) if t else float("nan"),
    }
    if reference is not None:
        r = [s for s in reference if s.n_bytes]
        ref = _micro_bpb(r)
        out.update(
            ref_n_texts=len(r),
            ref_bpb=ref,
            ref_bpb_median=statistics.median(s.bits_per_byte for s in r) if r else float("nan"),
            gap_bpb=out["bpb"] - ref,
            ratio_bpb=out["bpb"] / ref if ref and not math.isnan(ref) else float("nan"),
        )
    return out
