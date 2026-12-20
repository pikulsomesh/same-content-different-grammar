"""Native reference text, length-matched to the text being scored.

Per-text bits per byte falls with length (the first tokens of a text have no context), so a
reference must have the same length profile as the target. :func:`length_matched_sample` draws
reference segments whose UTF-8 byte lengths follow the target's quantile bins.

The default source is FineWeb-2 (``HuggingFaceFW/fineweb-2``, ODC-By 1.0; configs named
``<iso639-3>_<Script>``), natural web text in the same domain as Goldfish's training data. English
is not in FineWeb-2 and comes from ``HuggingFaceFW/fineweb`` (``sample-10BT``). Caveat: Goldfish may
have trained on some of the same web pages, which lowers reference bits per byte equally for every
text in a language; the covariate is the within-language gap, so this matters less than it seems,
but it is noted in the paper.
"""

from __future__ import annotations

import random
import re
from typing import Iterable, Sequence

# Sentence ends: Latin/Cyrillic/Greek, Devanagari danda, CJK, Arabic, Ethiopic, Myanmar.
_SENT_END = re.compile(r"(?<=[.!?;।॥。！？؟۔።၊။])\s+|(?<=[。！？])")

FINEWEB2 = "HuggingFaceFW/fineweb-2"
FINEWEB_EN = ("HuggingFaceFW/fineweb", "sample-10BT")


# FineWeb-2 names some languages by another code (macrolanguage or a related standard variety).
REF_EXTRA = {
    "cmn": ["cmn_Hani"],
    "pes": ["pes_Arab", "fas_Arab"],
    "tgl": ["tgl_Latn", "fil_Latn"],
    "swh": ["swh_Latn", "swa_Latn"],
    "arb": ["arb_Arab", "ara_Arab"],
    "gug": ["gug_Latn", "gui_Latn", "grn_Latn"],
    "ipk": ["ipk_Latn", "esk_Latn"],
}


def fineweb2_candidates(row: dict) -> list[str]:
    """FineWeb-2 config candidates for a ``languages.csv`` row, best first."""
    out = list(REF_EXTRA.get(row["lang"], []))
    out.append(f"{row['iso639_3']}_{row['iso15924']}")
    return list(dict.fromkeys(out))


def fineweb2_config(row: dict, available: set[str] | None = None) -> str:
    """First candidate present in ``available`` (or the first candidate when unknown)."""
    cands = fineweb2_candidates(row)
    if available:
        for c in cands:
            if c in available:
                return c
    return cands[0]


def segments(doc: str, max_join: int = 3) -> Iterable[str]:
    """Paragraphs, their sentences, and runs of up to ``max_join`` consecutive sentences."""
    for para in doc.split("\n"):
        para = " ".join(para.split())
        if not para:
            continue
        yield para
        sents = [s for s in _SENT_END.split(para) if s.strip()]
        if len(sents) < 2:
            continue
        for k in range(1, max_join + 1):
            for i in range(0, len(sents) - k + 1):
                yield " ".join(sents[i : i + k])


def length_matched_sample(
    target_lengths: Sequence[int], pool: Sequence[str], n: int, *, n_bins: int = 10, seed: int = 0
) -> list[str]:
    """Sample ``n`` pool segments whose byte lengths follow the target's length quantiles.

    Bins are target-length quantiles; each bin gets ``n / n_bins`` draws (without replacement where
    possible) from pool segments in the same length range. Bins with no pool segment are filled
    from the nearest non-empty bin, so short or idiosyncratic pools still return ``n`` texts.
    """
    if not target_lengths or not pool:
        return []
    rng = random.Random(seed)
    tl = sorted(target_lengths)
    n_bins = max(1, min(n_bins, len(tl)))
    edges = [tl[min(len(tl) - 1, (len(tl) * k) // n_bins)] for k in range(n_bins)] + [tl[-1] + 1]
    edges[0] = 0
    buckets: list[list[str]] = [[] for _ in range(n_bins)]
    hi = edges[-1] * 1.25
    for seg in pool:
        L = len(seg.encode("utf-8"))
        if L > hi:
            continue
        b = n_bins - 1
        for k in range(n_bins):
            if L < edges[k + 1]:
                b = k
                break
        buckets[b].append(seg)
    nonempty = [k for k in range(n_bins) if buckets[k]]
    if not nonempty:
        return []
    out: list[str] = []
    per = [n // n_bins + (1 if k < n % n_bins else 0) for k in range(n_bins)]
    for k in range(n_bins):
        src = buckets[k] or buckets[min(nonempty, key=lambda j: abs(j - k))]
        if len(src) >= per[k]:
            out.extend(rng.sample(src, per[k]))
        else:
            out.extend(rng.choice(src) for _ in range(per[k]))
    return out


def stream_reference_pool(config: str, *, max_docs: int = 2000, split: str = "train") -> list[str]:
    """Segments from the first ``max_docs`` documents of a FineWeb-2 (or FineWeb English) config."""
    from datasets import load_dataset

    if config.startswith("eng"):
        ds = load_dataset(FINEWEB_EN[0], name=FINEWEB_EN[1], split="train", streaming=True)
    else:
        ds = load_dataset(FINEWEB2, name=config, split=split, streaming=True)
    pool: list[str] = []
    for i, ex in enumerate(ds):
        if i >= max_docs:
            break
        pool.extend(segments(ex["text"]))
    return pool
