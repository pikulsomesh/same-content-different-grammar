"""Registry of transforms and of the named corpus variants built for the counterfactual arm."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from . import morph, prodrop, reorder, script
from .sentence import Sentence

TreeTransform = Callable[[Sentence], Sentence]
TextTransform = Callable[[str], str]


def identity(sent: Sentence) -> Sentence:
    """Parse and re-render only. This is the control every variant is compared against."""
    return sent


TRANSFORMS: dict[str, TreeTransform] = {
    "identity": identity,
    # clause order
    "svo": reorder.svo, "sov": reorder.sov, "vso": reorder.vso,
    "vos": reorder.vos, "osv": reorder.osv, "ovs": reorder.ovs,
    # head direction
    "postpositions": reorder.postpositions, "prepositions": reorder.prepositions,
    "relcl_pre": reorder.relcl_pre, "relcl_post": reorder.relcl_post,
    "head_final": reorder.head_final, "head_initial": reorder.head_initial,
    # morphology
    "gender_add": morph.gender_add, "gender_remove": morph.gender_remove, "case": morph.case,
    # pragmatics
    "prodrop": prodrop.prodrop,
}

TEXT_TRANSFORMS: dict[str, TextTransform] = {
    "romanize": script.romanize,
    "ipa": script.ipa,
}


def apply(sent: Sentence, names: Iterable[str]) -> Sentence:
    """Compose tree transforms left to right (``apply(s, ["sov", "case"])``)."""
    for n in names:
        sent = TRANSFORMS[n](sent)
    return sent


@dataclass(frozen=True)
class Variant:
    """A named corpus variant: tree transforms, then text transforms, applied to one base language."""

    name: str
    lang: str
    feature: str
    tree: tuple[str, ...] = ()
    text: tuple[str, ...] = ()
    note: str = ""

    @property
    def dirname(self) -> str:
        return f"{self.lang}-cf-{self.name}"


def _v(lang, name, feature, tree=(), text=(), note=""):
    return Variant(name=name, lang=lang, feature=feature, tree=tuple(tree), text=tuple(text), note=note)


# Brief section 12. English is the SVO base, Hindi the SOV base. Identity is the parsed-and-rendered
# control. word order x case is a 2 x 2 on English: identity, sov, case, sov_case.
VARIANTS: dict[str, Variant] = {v.dirname: v for v in [
    _v("eng", "identity", "control"),
    _v("eng", "sov", "clause order", ["sov"]),
    _v("eng", "vso", "clause order", ["vso"]),
    _v("eng", "postpositions", "head direction", ["postpositions"]),
    _v("eng", "relcl_pre", "head direction", ["relcl_pre"]),
    _v("eng", "head_final", "head direction", ["head_final"], note="postpositions + prenominal relative clauses"),
    _v("eng", "gender_add", "gender", ["gender_add"]),
    _v("eng", "case", "case marking", ["case"]),
    _v("eng", "sov_case", "clause order x case marking", ["sov", "case"]),
    _v("eng", "vso_case", "clause order x case marking", ["vso", "case"]),
    _v("eng", "prodrop", "pro-drop", ["prodrop"]),
    _v("hin", "identity", "control"),
    _v("hin", "svo", "clause order", ["svo"]),
    _v("hin", "vso", "clause order", ["vso"]),
    _v("hin", "prepositions", "head direction", ["prepositions"]),
    _v("hin", "relcl_post", "head direction", ["relcl_post"]),
    _v("hin", "head_initial", "head direction", ["head_initial"], note="prepositions + postnominal relative clauses"),
    _v("hin", "gender_remove", "gender", ["gender_remove"]),
    _v("hin", "prodrop", "pro-drop", ["prodrop"], note="drop all remaining subject pronouns"),
    _v("hin", "romanize", "script", text=["romanize"], note="ISO 15919 Latin transliteration"),
    _v("hin", "ipa", "script", text=["ipa"], note="broad IPA with rule-based schwa deletion"),
]}


def variants_for(lang: str) -> list[Variant]:
    return [v for v in VARIANTS.values() if v.lang == lang]
