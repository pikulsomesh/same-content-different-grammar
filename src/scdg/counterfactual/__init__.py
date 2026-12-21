"""Counterfactual arm: deterministic single-feature rewrites of a parsed corpus (brief section 12).

Tree-level API (composable)::

    from scdg.counterfactual import read_conllu, apply, render
    for sent in read_conllu("train.conllu"):
        print(render(apply(sent, ["sov", "case"])))

Every entry of :data:`TRANSFORMS` maps a :class:`Sentence` to a new :class:`Sentence`;
:func:`render` is the separate, final linearization step. Script transforms in
:data:`TEXT_TRANSFORMS` are str -> str and run after rendering.
"""

from .morph import GenderRemover
from .registry import TEXT_TRANSFORMS, TRANSFORMS, VARIANTS, Variant, apply, variants_for
from .sentence import Sentence, Word, format_conllu, parse_conllu_string, read_conllu, render, write_conllu

__all__ = [
    "TEXT_TRANSFORMS",
    "TRANSFORMS",
    "VARIANTS",
    "GenderRemover",
    "Sentence",
    "Variant",
    "Word",
    "apply",
    "format_conllu",
    "parse_conllu_string",
    "read_conllu",
    "render",
    "variants_for",
    "write_conllu",
]
