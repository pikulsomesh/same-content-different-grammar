"""Stacking counterfactual features into one engineered English variant (RQ4, exploratory).

Two pieces:

1. ``select_features`` - the rule, fixed *before* any counterfactual result is seen, that decides which single
   feature transforms enter the engineered variant. Fixing it now keeps RQ4 from becoming a search over
   combinations (a garden of forking paths).
2. ``build_pipeline`` / ``apply_pipeline`` - stack the chosen transforms in one canonical order, refusing
   combinations that set the same feature twice.

The single-feature transforms come from ``scdg.counterfactual.TRANSFORMS``; RQ4 adds ``regularize_en`` (see
``scdg.rq4.morph``).
"""
from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

from .morph import RQ4_TRANSFORMS
from .types import Sentence, Transform

# Mutually exclusive settings of one feature. At most one member of a group may be in a pipeline.
FEATURE_GROUPS: dict[str, tuple[str, ...]] = {
    "clause_order": ("svo", "sov", "vso", "vos", "osv", "ovs", "verb_final"),
    "adposition": ("prepositions", "postpositions"),
    "relative_clause": ("relcl_pre", "relcl_post"),
    "head_direction": ("head_initial", "head_final"),
    "gender": ("gender_add", "gender_remove"),
    "case": ("case", "case_pron"),
    "pro_drop": ("prodrop",),
    "regularity": ("regularize_en",),
    "positive_control": ("localshuffle", "localshuffle_p25", "localshuffle_p10", "parsenoise"),  # H1b controls only
    "morphological_type": ("fusionalize", "flexivize"),  # Turkish only (H2b); RQ4 builds on English
}

# Transforms that ``select_features`` must skip: controls, not grammar features. ``build_pipeline`` still accepts
# them for explicit stacks.
NOT_SELECTABLE: frozenset[str] = frozenset({"localshuffle", "localshuffle_p25", "localshuffle_p10", "parsenoise",
                                           "fusionalize", "flexivize"})

# Canonical stacking order. Morphology is added while the tree is still in base order (agreement and case
# marking read grammatical relations, not positions); pronoun dropping comes next because it removes words;
# reorderings come last, most local first, so a clause-level move carries already-reordered phrases with it.
CANONICAL_ORDER: tuple[str, ...] = (
    "regularize_en",
    "gender_add",
    "gender_remove",
    "case",
    "case_pron",
    "fusionalize",
    "flexivize",
    "prodrop",
    "prepositions",
    "postpositions",
    "relcl_pre",
    "relcl_post",
    "head_initial",
    "head_final",
    "svo",
    "sov",
    "vso",
    "vos",
    "osv",
    "ovs",
    "verb_final",
    "localshuffle",
    "localshuffle_p25",
    "localshuffle_p10",
    "parsenoise",
)

# head_final/head_initial are bundles of adposition + relative-clause order; they cannot be stacked with them.
BUNDLES = {"head_final": {"adposition", "relative_clause"}, "head_initial": {"adposition", "relative_clause"}}


def group_of(name: str) -> str:
    for g, members in FEATURE_GROUPS.items():
        if name in members:
            return g
    raise KeyError(f"{name!r} is not a feature transform known to RQ4")


def registry() -> dict[str, Transform]:
    """All transforms RQ4 can stack: the counterfactual registry (if importable) plus RQ4's own."""
    reg: dict[str, Transform] = {}
    try:  # pragma: no cover - depends on scdg.counterfactual being merged
        from scdg.counterfactual import TRANSFORMS  # type: ignore[attr-defined]

        reg.update(TRANSFORMS)
    except ImportError:
        pass
    reg.update(RQ4_TRANSFORMS)
    return reg


def build_pipeline(names: Iterable[str]) -> list[str]:
    """Validate a feature set and return it in canonical order."""
    names = list(dict.fromkeys(names))
    seen: dict[str, str] = {}
    for n in names:
        g = group_of(n)
        if g in seen:
            raise ValueError(f"{n!r} and {seen[g]!r} both set feature {g!r}")
        seen[g] = n
    for n in names:
        for g in BUNDLES.get(n, ()):
            if g in seen:
                raise ValueError(f"{n!r} already sets {g!r}; drop {seen[g]!r}")
    return sorted(names, key=CANONICAL_ORDER.index)


def apply_pipeline(sent: Sentence, names: Sequence[str], transforms: Mapping[str, Transform] | None = None) -> Sentence:
    transforms = registry() if transforms is None else transforms
    missing = [n for n in names if n not in transforms]
    if missing:
        raise KeyError(f"transforms not available yet: {missing}")
    for n in build_pipeline(names):
        sent = transforms[n](sent)
    return sent


# --------------------------------------------------------------------------------------------------------------
# Selection rule (pre-specified)


@dataclass(frozen=True)
class FeatureEffect:
    """Paired effect of one single-feature transform on the English base corpus.

    ``per_verse_delta`` holds, for each held-out verse, the seed-mean difference (variant minus
    parse-relinearize identity control) in the selection metric, in bits. Negative = the variant is learned
    better. Verse order must be identical across transforms.
    """

    name: str
    per_verse_delta: Sequence[float]


@dataclass(frozen=True)
class Selection:
    chosen: list[str]
    table: list[dict]


def _bootstrap_upper(deltas: Sequence[float], n_boot: int, alpha: float, rng: random.Random) -> float:
    n = len(deltas)
    means = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += deltas[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[min(n_boot - 1, math.ceil((1 - alpha) * n_boot) - 1)]


def transform_seed(seed: int, name: str) -> int:
    """Bootstrap seed for one transform: stable across runs and Python versions (no ``hash()``)."""
    return int.from_bytes(hashlib.sha256(f"{seed}:{name}".encode()).digest()[:8], "big")


def select_features(
    effects: Iterable[FeatureEffect],
    *,
    min_gain: float = 0.0,
    n_boot: int = 2000,
    alpha: float = 0.05,
    seed: int = 0,
) -> Selection:
    """Pre-registered rule for the engineered variant.

    A transform is *helpful* if the mean per-verse delta is below ``-min_gain`` and the one-sided
    ``1 - alpha`` upper bootstrap bound (verses resampled; one generator per transform, seeded from ``seed`` and a
    stable hash of its name, so a transform's bound does not depend on which others are listed or their order) is
    below zero. From each feature group
    the most helpful transform is kept; bundles (head_final/head_initial) are kept only if they beat the sum of
    their parts' best members. Ties break by canonical order. Returns the chosen pipeline plus a table for the
    paper's appendix.
    """
    rows = []
    for e in effects:
        if e.name in NOT_SELECTABLE:
            continue
        d = list(e.per_verse_delta)
        mean = sum(d) / len(d)
        upper = _bootstrap_upper(d, n_boot, alpha, random.Random(transform_seed(seed, e.name)))
        rows.append({"name": e.name, "group": group_of(e.name), "mean_delta": mean, "upper": upper,
                     "helpful": mean < -min_gain and upper < 0})
    best: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: (r["mean_delta"], CANONICAL_ORDER.index(r["name"]))):
        if r["helpful"] and r["group"] not in best:
            best[r["group"]] = r
    for bundle, parts in BUNDLES.items():
        if bundle not in [r["name"] for r in best.values()]:
            continue
        g = group_of(bundle)
        parts_gain = sum(best[p]["mean_delta"] for p in parts if p in best)
        if best[g]["mean_delta"] >= parts_gain:
            del best[g]
        else:
            for p in parts:
                best.pop(p, None)
    chosen = build_pipeline(r["name"] for r in best.values())
    for r in rows:
        r["chosen"] = r["name"] in chosen
    return Selection(chosen, rows)


# Variants trained in RQ4, besides the selected one. Fixed now so the comparison set cannot grow after results.
FIXED_VARIANTS: dict[str, list[str]] = {
    # The typologically "consistent head-final" language: verb-final, postpositions, prenominal relatives,
    # case-marked (the 2 x 2 word order x case cell that typology predicts is easiest for verb-final order).
    "consistent_head_final": ["case_pron", "head_final", "sov"],  # confirmatory case transform (prereg §5 H4)
    # Maximally regular, analytic English: no irregular inflection, no gender, overt pronouns.
    "regular_english": ["regularize_en"],
}
