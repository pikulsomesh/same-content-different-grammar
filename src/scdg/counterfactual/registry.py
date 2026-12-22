"""Registry of transforms and of the named corpus variants built for the counterfactual arm."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from . import fusion, impossible, morph, prodrop, reorder, script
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
    "vos": reorder.vos, "osv": reorder.osv, "ovs": reorder.ovs, "verb_final": reorder.verb_final,
    # head direction
    "postpositions": reorder.postpositions, "prepositions": reorder.prepositions,
    "relcl_pre": reorder.relcl_pre, "relcl_post": reorder.relcl_post,
    "head_final": reorder.head_final, "head_initial": reorder.head_initial,
    # morphology
    "gender_add": morph.gender_add, "gender_remove": morph.gender_remove, "case": morph.case, "case_pron": morph.case_pron,
    # positive control (H1b)
    "localshuffle": impossible.localshuffle,
    "localshuffle_p10": impossible.localshuffle_p10, "localshuffle_p25": impossible.localshuffle_p25,
    "parsenoise": impossible.parsenoise,
    # pragmatics
    "prodrop": prodrop.prodrop,
    # morphological type (Turkish, prereg H2b)
    "fusionalize": fusion.fusionalize,
    "flexivize": fusion.flexivize,
}

TEXT_TRANSFORMS: dict[str, TextTransform] = {
    "romanize": script.romanize,
    "ipa": script.ipa,
    "vi_strip_tones": script.vi_strip_tones,
}
# Text transforms registered as lossless, with their inverse: the build checks every line round-trips.
TEXT_INVERSES: dict[str, TextTransform] = {"romanize": script.deromanize}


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
    _v("eng", "sov", "core argument order (S/O/V)", ["sov"], note="permutes S, O and V blocks only; not a full verb-final grammar"),
    _v("eng", "xov", "verb-final order (X-O-V)", ["verb_final"],
       note="H1b primary: objects, obliques, adverbials and clausal complements before a clause-final verb; prepositions kept"),
    _v("eng", "vso", "core argument order (S/O/V)", ["vso"], note="permutes S, O and V blocks only; not a full verb-initial grammar"),
    _v("eng", "postpositions", "adposition order", ["postpositions"]),
    _v("eng", "relcl_pre", "relative clause order", ["relcl_pre"]),
    _v("eng", "head_final", "adposition + relative clause order", ["head_final"], note="postpositions + prenominal relative clauses"),
    _v("eng", "gender_add", "gender", ["gender_add"], note="artificial grammatical gender (hash-assigned noun classes)"),
    _v("eng", "case", "case marking", ["case"], note="exploratory: overt NP case on noun heads, added to English's existing pronoun case"),
    _v("eng", "case_pron", "case marking", ["case_pron"], note="confirmatory H4 case transform: pronouns take the role suffixes too (one case system)"),
    _v("eng", "sov_case_pron", "core argument order x case marking", ["sov", "case_pron"], note="2 x 2 cell with the confirmatory case transform"),
    _v("eng", "sov_case", "core argument order x case marking", ["sov", "case"]),
    _v("eng", "vso_case", "core argument order x case marking", ["vso", "case"]),
    _v("eng", "consistent_head_final", "harmonic head-final bundle", ["case_pron", "head_final", "sov"],
       note="prereg H4 prediction 2 and H1b secondary: case (confirmatory case_pron) + postpositions + prenominal relatives + SOV; same stack as RQ4 and UN"),
    _v("eng", "prodrop", "maximal pro-drop", ["prodrop"], note="upper bound: every personal subject pronoun deleted, not discourse-conditioned"),
    _v("eng", "parsenoise", "parse-noise control", ["parsenoise"],
       note="exploratory, not registered for the Bible arm: same transform as the UN H1b parse-noise control (swaps two units "
            "at one hash-chosen head in ~25% of sentences), to test whether the Bible reorder costs are parser noise"),
    _v("tur", "identity", "control"),
    _v("tur", "fusionalize", "morphological type (agglutinative -> fusional)", ["fusionalize"],
       note="prereg H2b: noun number+possessor+case and verb TAM+copula+person chains -> one portmanteau ending per bundle"),
    _v("tur", "flexive", "morphological type (agglutinative -> flexive fusional)", ["flexivize"],
       note="second review R1-2: fusionalize with 3 lexically conditioned inflection classes (stem hash), each its own ending table"),
    _v("hin", "identity", "control"),
    _v("hin", "svo", "core argument order (S/O/V)", ["svo"], note="permutes S, O and V blocks only; not a full verb-medial grammar"),
    _v("hin", "vso", "core argument order (S/O/V)", ["vso"], note="permutes S, O and V blocks only; not a full verb-initial grammar"),
    _v("hin", "prepositions", "adposition order", ["prepositions"]),
    _v("hin", "relcl_post", "relative clause order", ["relcl_post"], note="weak: ~2% of sentences; Hindi correlatives (jo ... vah) out of scope"),
    _v("hin", "head_initial", "adposition + relative clause order", ["head_initial"], note="prepositions + postnominal relative clauses"),
    _v("hin", "gender_remove", "gender", ["gender_remove"]),
    _v("hin", "prodrop", "maximal pro-drop", ["prodrop"], note="upper bound: every remaining personal subject pronoun deleted"),
    _v("hin", "romanize", "script", text=["romanize"], note="lossless ISO 15919 Latin transliteration (build checks deromanize round-trip on every line)"),
    _v("hin", "ipa", "script", text=["ipa"], note="approximate broad phonemic IPA (rule-based schwa deletion)"),
]}


def variants_for(lang: str) -> list[Variant]:
    return [v for v in VARIANTS.values() if v.lang == lang]
