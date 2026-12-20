"""Morphological transforms: add grammatical gender (English), remove it (Hindi), add case (English).

Suffix inventories are module constants so a paper appendix can quote them exactly; they are
invented, phonotactically plain strings chosen so they are not English inflections.
"""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from collections.abc import Iterable

from .sentence import Sentence, Word

# ----- shared helpers -----------------------------------------------------------------------------
NOMINAL_UPOS = {"NOUN", "PROPN", "PRON"}


def _role_owner(sent: Sentence, w: Word) -> Word:
    """Follow ``conj`` links up to the first conjunct (coordinated nouns share their role)."""
    seen = set()
    while w.deprel == "conj" and w.head and w.id not in seen:
        seen.add(w.id)
        w = sent.word(w.head)
    return w


def _with_forms(sent: Sentence, forms: dict[int, str]) -> Sentence:
    out = sent.copy()
    for wid, form in forms.items():
        out.word(wid).form = form
    return out


# ----- English: add case --------------------------------------------------------------------------
CASE_SUFFIX = {"nsubj": "ka", "obj": "ri", "iobj": "mu"}
CASE_UPOS = {"NOUN", "PROPN"}


def case(sent: Sentence) -> Sentence:
    """Add a role suffix to the head noun of every subject (nominative), object (accusative) and
    indirect object (dative). Coordinated nouns take their first conjunct's role. Pronouns are left
    alone (English already marks case on them)."""
    forms = {}
    for w in sent:
        if w.upos not in CASE_UPOS:
            continue
        owner = _role_owner(sent, w)
        rel = owner.base_rel
        if rel in CASE_SUFFIX and owner.upos in CASE_UPOS | {"PRON"}:
            forms[w.id] = w.form + CASE_SUFFIX[rel]
    return _with_forms(sent, forms)


# ----- English: add gender -----------------------------------------------------------------------
GENDER_SUFFIX = {"Masc": "o", "Fem": "a"}
DEFAULT_GENDER = "Masc"  # agreement default for referents with no gender (I, you, it, they, clauses)

PRONOUN_GENDER = {
    "he": "Masc", "him": "Masc", "his": "Masc", "himself": "Masc",
    "she": "Fem", "her": "Fem", "hers": "Fem", "herself": "Fem",
}
# Nouns with natural (sex-based) gender; all other nouns get an arbitrary but fixed class.
NOUN_GENDER = {
    **{n: "Masc" for n in (
        "man", "men", "father", "son", "brother", "husband", "king", "prince", "lord", "boy",
        "uncle", "nephew", "grandfather", "grandson", "bridegroom", "groom", "priest", "master",
        "ram", "bull", "god", "he-goat", "sir", "gentleman", "patriarch",
    )},
    **{n: "Fem" for n in (
        "woman", "women", "mother", "daughter", "sister", "wife", "queen", "princess", "lady",
        "girl", "aunt", "niece", "grandmother", "granddaughter", "bride", "widow", "maid",
        "maiden", "virgin", "harlot", "prostitute", "ewe", "cow", "goddess", "mistress",
        "concubine", "handmaid", "midwife", "heifer",
    )},
}


def noun_gender(lemma: str) -> str:
    """Gender class of a noun lemma: natural gender if known, else a fixed hash of the lemma."""
    key = lemma.lower()
    if key in NOUN_GENDER:
        return NOUN_GENDER[key]
    h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
    return "Masc" if h % 2 == 0 else "Fem"


def word_gender(sent: Sentence, w: Word) -> str:
    """Gender a word controls for agreement."""
    if w.upos == "PRON":
        return PRONOUN_GENDER.get(w.form.lower(), PRONOUN_GENDER.get(w.lemma.lower(), DEFAULT_GENDER))
    if w.upos in ("NOUN", "PROPN"):
        return noun_gender(w.lemma if w.lemma != "_" else w.form)
    return DEFAULT_GENDER


def gender_add(sent: Sentence) -> Sentence:
    """Add gender agreement suffixes to adjectives (agreeing with their noun) and to the finite
    verb of each clause (agreeing with its subject).

    - attributive adjectives (``amod``) agree with the noun they modify;
    - in a clause with a subject, the first auxiliary or copula carries agreement, or the main
      verb when there is none; a predicative adjective also agrees with the subject;
    - subjects with no gender (I, you, they, clauses) trigger the default class (masculine).
    """
    forms: dict[int, str] = {}
    cm = sent.children_map()
    for w in sent:
        if w.upos == "ADJ" and w.base_rel == "amod" and w.head:
            ctrl = sent.word(w.head)
            if ctrl.upos in NOMINAL_UPOS:
                forms[w.id] = w.form + GENDER_SUFFIX[word_gender(sent, ctrl)]
    for h in sent:
        subj = [sent.word(c) for c in cm[h.id] if sent.word(c).base_rel in ("nsubj", "csubj")]
        if not subj:
            continue
        s = subj[0]
        g = word_gender(sent, s) if s.base_rel == "nsubj" else DEFAULT_GENDER
        kids = [sent.word(c) for c in cm[h.id]]
        aux = [k for k in kids if k.base_rel in ("aux", "cop")]
        target = aux[0] if aux else (h if h.upos in ("VERB", "AUX") else None)
        if target is not None and target.id not in forms:
            forms[target.id] = target.form + GENDER_SUFFIX[g]
        if h.upos == "ADJ" and h.id not in forms:
            forms[h.id] = h.form + GENDER_SUFFIX[g]
    return _with_forms(sent, forms)


# ----- Hindi: remove gender ----------------------------------------------------------------------
AGREEING_UPOS = {"ADJ", "VERB", "AUX", "DET", "NUM", "ADP", "PRON"}
# feminine -> masculine for verbs whose stem changes (lemma-keyed; sg, pl)
_IRREGULAR = {
    "दे": ("दिया", "दिए"), "ले": ("लिया", "लिए"), "कर": ("किया", "किए"), "पी": ("पिया", "पिए"),
    "जा": ("गया", "गए"), "हो": ("हुआ", "हुए"),
}


def _is_agreement_target(w: Word) -> bool:
    if w.feats.get("Gender") != "Fem" or w.upos not in AGREEING_UPOS:
        return False
    if w.upos == "PRON":
        return w.feats.get("Poss") == "Yes"  # possessives agree (मेरी -> मेरा); plain pronouns don't
    if w.upos == "ADP":
        return w.lemma in ("का",) or w.form in ("की",)  # genitive postposition
    return True


def _masc_is_plural(feats: dict[str, str]) -> bool:
    """Masculine -e form (plural, or oblique: HDTB tags the oblique case as Acc)."""
    return feats.get("Number") == "Plur" or feats.get("Case") in ("Acc", "Obl")


NOMINAL_AGREEMENT_UPOS = {"ADJ", "DET", "NUM", "ADP", "PRON"}
INVARIANT_CHECK_UPOS = {"ADJ", "DET", "NUM", "PRON"}
INVARIANT_SHARE = 0.25


def _controller(sent: Sentence, w: Word) -> Word | None:
    """The noun a nominal agreement word agrees with: the head noun of an adjective/determiner,
    or the possessed noun for a genitive (का/की/के attaches to the possessor, which attaches to
    the possessed noun)."""
    h = sent.word(w.head) if w.head else None
    if w.upos == "ADP" and h is not None:
        h = sent.word(h.head) if h.head else None
    return h


def masculine_by_rule(w: Word, plural: bool | None = None) -> str:
    """Rule-based feminine -> masculine form for Hindi agreement words.

    ``plural`` selects the masculine -e ending (plural or oblique); by default it is read from the
    word's own features."""
    form = w.form
    if plural is None:
        plural = _masc_is_plural(w.feats)
    if w.upos in ("VERB", "AUX") and w.lemma in _IRREGULAR and w.feats.get("Aspect") == "Perf":
        return _IRREGULAR[w.lemma][1 if plural else 0]
    for fem in ("ईं", "यीं", "ई", "यी"):
        if form.endswith(fem) and len(form) > len(fem):
            stem = form[: -len(fem)]
            if stem.endswith(("ु", "ू")):
                return stem + ("ए" if plural or fem.endswith("ं") else "आ")
            return stem + ("ए" if plural or fem.endswith("ं") else "या")
    if form.endswith("ीं"):
        return form[:-2] + "े"
    if form.endswith("ी"):
        return form[:-1] + ("े" if plural else "ा")
    return form


class GenderRemover:
    """Neutralize Hindi gender agreement by replacing feminine agreement forms with masculine ones.

    - Verbs and auxiliaries: the masculine form is looked up in the corpus when possible (:meth:`fit`
      records, for every lemma + UPOS + features-without-Gender, the most frequent masculine form);
      unseen combinations fall back to :func:`masculine_by_rule`.
    - Adjectives, possessives, ordinals and the genitive का/की/के: the -ā vs -ē ending follows the
      number and case of the noun they agree with (the treebank's own Case feature on these words
      is unreliable), via :func:`masculine_by_rule`.
    - Words whose feminine form is also attested as masculine (invariant adjectives such as पापी)
      are left alone. Nouns keep their lexical gender.
    """

    def __init__(self) -> None:
        self.table: dict[tuple, str] = {}
        self.masc_forms: dict[tuple, set[str]] = defaultdict(set)
        self.hits = Counter()

    @staticmethod
    def _key(w: Word) -> tuple:
        feats = tuple(sorted((k, v) for k, v in w.feats.items() if k != "Gender"))
        return (w.lemma, w.upos, feats)

    def fit(self, sents: Iterable[Sentence]) -> GenderRemover:
        counts: dict[tuple, Counter] = defaultdict(Counter)
        by_gender: dict[tuple, Counter] = defaultdict(Counter)
        for s in sents:
            for w in s:
                if w.upos not in AGREEING_UPOS:
                    continue
                g = w.feats.get("Gender")
                if g == "Masc":
                    counts[self._key(w)][w.form] += 1
                if g in ("Masc", "Fem"):
                    by_gender[(w.lemma, w.upos, w.form)][g] += 1
        self.table = {k: c.most_common(1)[0][0] for k, c in counts.items()}
        # a form is invariant if it is tagged masculine at least INVARIANT_SHARE of the time
        self.masc_forms = defaultdict(set)
        for (lemma, upos, form), c in by_gender.items():
            if c["Masc"] >= INVARIANT_SHARE * (c["Masc"] + c["Fem"]):
                self.masc_forms[(lemma, upos)].add(form)
        return self

    def masculine(self, sent: Sentence, w: Word) -> str:
        if w.upos in INVARIANT_CHECK_UPOS and w.form in self.masc_forms.get((w.lemma, w.upos), ()):
            self.hits["invariant"] += 1
            return w.form
        if w.upos in NOMINAL_AGREEMENT_UPOS:
            ctrl = _controller(sent, w)
            plural = _masc_is_plural(ctrl.feats) if ctrl is not None else None
            if w.upos == "ADP" and any(
                x.head == w.head and x.id > w.id and x.base_rel == "case" for x in sent
            ):
                plural = True  # compound postposition (की ओर, की तरह): always oblique -> के
            self.hits["rule"] += 1
            return masculine_by_rule(w, plural)
        k = self._key(w)
        if k in self.table:
            self.hits["corpus"] += 1
            return self.table[k]
        self.hits["rule"] += 1
        return masculine_by_rule(w)

    def __call__(self, sent: Sentence) -> Sentence:
        out = sent.copy()
        forms = {w.id: self.masculine(sent, w) for w in sent if _is_agreement_target(w)}
        for wid, form in forms.items():
            out.word(wid).form = form
            out.word(wid).feats["Gender"] = "Masc"
        return out


def gender_remove(sent: Sentence) -> Sentence:
    """Rule-only Hindi gender removal (use a fitted :class:`GenderRemover` for whole corpora)."""
    return GenderRemover()(sent)
