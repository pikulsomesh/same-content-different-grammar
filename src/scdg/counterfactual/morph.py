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
CASE_UPOS = {"NOUN", "PROPN", "PRON"}
# English pronoun case is suppletive (him, them). To leave one case system, not two, object forms
# are first reset to the nominative stem and then take the same suffix as nouns: him -> he + ri.
PRONOUN_NOMINATIVE = {
    "me": "I", "him": "he", "her": "she", "us": "we", "them": "they", "whom": "who", "thee": "thou",
}


def _pronoun_stem(w: Word) -> str:
    low = w.form.lower()
    if low not in PRONOUN_NOMINATIVE or w.upos != "PRON" or w.feats.get("Poss") == "Yes":
        return w.form
    stem = PRONOUN_NOMINATIVE[low]
    if w.form[:1].isupper() and stem != "I":
        stem = stem[:1].upper() + stem[1:]
    return stem


def _case(sent: Sentence, heads: set[str]) -> Sentence:
    forms = {}
    for w in sent:
        if w.upos not in heads or w.feats.get("Poss") == "Yes":
            continue
        owner = _role_owner(sent, w)
        rel = owner.base_rel
        if rel in CASE_SUFFIX and owner.upos in CASE_UPOS:
            forms[w.id] = (_pronoun_stem(w) if w.upos == "PRON" else w.form) + CASE_SUFFIX[rel]
    return _with_forms(sent, forms)


def case(sent: Sentence) -> Sentence:
    """Overt noun-phrase case added to English's existing pronoun case.

    One suffix per core-argument noun phrase, on its head noun or proper noun (as in Turkish or
    Hindi, where determiners and adjectives never take case): subject (nominative ``-ka``), object
    (accusative ``-ri``), indirect object (dative ``-mu``). Coordinated nouns take their first
    conjunct's role. Pronouns keep English's suppletive case (he/him), so the result is a mixed
    system; :func:`case_pron` is the ablation that removes that mix.
    """
    return _case(sent, {"NOUN", "PROPN"})


def case_pron(sent: Sentence) -> Sentence:
    """Ablation of :func:`case` with pronouns in the same system: personal and relative pronouns
    heading a core argument take the role suffix too, after English's suppletive object forms are
    reset to the nominative stem (him -> he-ri). Possessive pronouns (his) are not arguments."""
    return _case(sent, CASE_UPOS)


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


NONFINITE = {"Inf", "Ger"}


def _clause_subject(sent: Sentence, h: Word, cm: dict[int, list[int]], depth: int = 0) -> Word | None:
    """The word whose gender a clause agrees with: its own subject; for a subjectless conjunct, the
    first conjunct's subject; for a relative clause whose subject is a relative pronoun, the noun
    the clause modifies."""
    subj = [sent.word(c) for c in cm[h.id] if sent.word(c).base_rel in ("nsubj", "csubj")]
    if subj:
        s = subj[0]
        if s.base_rel == "nsubj" and s.feats.get("PronType") == "Rel" and h.deprel.startswith("acl") and h.head:
            return sent.word(h.head)
        return s
    if h.deprel == "conj" and h.head and depth < 10:
        return _clause_subject(sent, sent.word(h.head), cm, depth + 1)
    return None


def gender_add(sent: Sentence) -> Sentence:
    """Add gender agreement suffixes (artificial grammatical gender).

    - attributive adjectives (``amod``) agree with the noun they modify;
    - in every clause with a recoverable subject (its own; a first conjunct's, for coordinated
      verbs; the modified noun, for relative clauses), **every** auxiliary and copula, the main
      verb and a predicative adjective agree with that subject;
    - non-finite verbs without a subject (infinitives, gerunds) and imperatives do not agree;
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
        kids = [sent.word(c) for c in cm[h.id]]
        aux = [k for k in kids if k.base_rel in ("aux", "cop")]
        is_pred = h.upos in ("VERB", "AUX") or bool(aux)
        if not is_pred:
            continue
        s = _clause_subject(sent, h, cm)
        if s is None:
            continue
        g = word_gender(sent, s) if s.base_rel != "csubj" else DEFAULT_GENDER
        targets = list(aux)
        if h.upos in ("VERB", "AUX") or (h.upos == "ADJ" and aux):
            targets.append(h)
        for t in targets:
            if t.id not in forms:
                forms[t.id] = t.form + GENDER_SUFFIX[g]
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
INVARIANT_MIN = 2  # one masculine tag on a feminine-looking form is more likely a tagging error
FEMININE_ENDINGS = ("ी", "ीं", "ई", "ईं", "यी", "यीं")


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
        # a form is invariant if it is tagged masculine at least INVARIANT_MIN times and at least
        # INVARIANT_SHARE of the time
        self.masc_forms = defaultdict(set)
        for (lemma, upos, form), c in by_gender.items():
            if c["Masc"] >= INVARIANT_MIN and c["Masc"] >= INVARIANT_SHARE * (c["Masc"] + c["Fem"]):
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
            form = self.table[k]
            # a corpus answer that still looks feminine is only trusted if that form is genuinely
            # masculine-tagged often enough (दिखाई in दिखाई देना); otherwise it is a tagging error
            if not form.endswith(FEMININE_ENDINGS) or form in self.masc_forms.get((w.lemma, w.upos), ()):
                self.hits["corpus"] += 1
                return form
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


def audit_gender_remove(sents: Iterable[Sentence], remover: GenderRemover) -> dict:
    """Count what Hindi gender removal leaves behind (linguist review Q29).

    - ``residual_feminine``: agreement targets whose output still ends in a feminine ending,
      by (UPOS, lemma, form), so systematic leftovers are visible;
    - ``kept_as_invariant``: targets left alone because the form is attested as masculine
      (the 25% rule), listed so each can be checked by hand;
    - ``ke_from_singular_direct``: genitives turned into के although the possessed noun is
      singular and direct (the masculine-oblique / plural ambiguity of के) - expected to be 0
      except for compound postpositions (की ओर -> के ओर).
    """
    targets = 0
    residual: Counter = Counter()
    invariant: Counter = Counter()
    ke_sd = 0
    for s in sents:
        out = remover(s)
        for w, o in zip(s, out):
            if not _is_agreement_target(w):
                continue
            targets += 1
            if o.form == w.form and w.upos in INVARIANT_CHECK_UPOS:
                invariant[(w.upos, w.lemma, w.form)] += 1
            if o.form.endswith(FEMININE_ENDINGS):
                residual[(w.upos, w.lemma, w.form)] += 1
            if w.upos == "ADP" and o.form == "के":
                ctrl = _controller(s, w)
                if ctrl is not None and not _masc_is_plural(ctrl.feats) and not any(
                    x.head == w.head and x.id > w.id and x.base_rel == "case" for x in s
                ):
                    ke_sd += 1
    return {
        "agreement_targets": targets,
        "residual_feminine": sum(residual.values()),
        "residual_feminine_by_form": [[*k, v] for k, v in residual.most_common()],
        "kept_as_invariant": sum(invariant.values()),
        "kept_as_invariant_by_form": [[*k, v] for k, v in invariant.most_common()],
        "ke_from_singular_direct": ke_sd,
    }
