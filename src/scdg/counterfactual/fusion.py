"""Turkish "fusionalize" (prereg H2b): agglutinative suffix chains -> one portmanteau ending each.

Turkish strings one suffix per meaning: ``ev-ler-im-de`` "house-PL-1SG.POSS-LOC", ``gel-iyor-du-m``
"come-PROG-PAST-1SG". This transform replaces each such inflectional chain with a single opaque
ending chosen by the *whole feature bundle*, as a fusional language would (Latin ``-ibus`` for
dative/ablative plural, Spanish ``-é`` for 1sg preterite), and changes nothing else:

- **Nouns** (UPOS ``NOUN``/``PROPN``): number + possessor + case, e.g. ``evlerimde`` ->
  ``ev`` + ending(Plur, 1sg possessor, Loc).
- **Finite verbs** (UPOS ``VERB``): tense/aspect/mood + copula + person/number, e.g.
  ``geliyordum`` -> ``gel`` + ending(PROG, past copula, 1sg). Negation, voice and derivation stay
  in the stem, except the negative aorist (``-mAz``), which is itself one cell of the paradigm.

**One ending per bundle.** :data:`ENDINGS` is a fixed bijective table from bundles to invented
CVC endings (:data:`NOUN_ENDINGS`, :data:`VERB_ENDINGS`). The vowel slot of an ending is an
archiphoneme that follows Turkish vowel harmony with the stem (``A`` = a/e, ``I`` = ı/i/u/ü), so
vowel harmony, a separate typological feature, is left as it was. Every ending has three letters,
so the endings form a suffix code. Lexical aorist classes (``gel-ir`` vs ``yap-ar``) are separate
paradigm cells, like conjugation classes in Latin.

**Information preserving.** A chain is fused only if regenerating it from the stem and the bundle
with the Turkish morphophonology below (vowel harmony, d/t and c/ç assimilation, y/n/s buffers,
k -> ğ) reproduces the original letters exactly. :func:`defuse` inverts the transform word by word,
and the build checks the round trip on every changed word (:func:`fusion_stats`).

**Parse gating.** Bundles for nouns come from the parser's ``Case``/``Number``/``*[psor]``
features; verb bundles come from the surface, and the parser must agree on person and number. A
word that does not match (parser error, irregular form, pronoun) is left unchanged and counted
as uncovered. Personal pronouns, participles, converbs and verbal nouns are out of scope.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from .sentence import Sentence

# ----- Turkish letters -----------------------------------------------------------------------------
VOWELS = "aeıioöuü"
FRONT = set("eiöü")
ROUNDED = set("oöuü")
VOICELESS = set("çfhkpsşt")
LETTERS = set("abcçdefgğhıijklmnoöprsştuüvyz")
APOSTROPHES = "'’"


def tr_lower(s: str) -> str:
    """Turkish lowercase that keeps string length (``İ`` -> ``i``, ``I`` -> ``ı``)."""
    return s.replace("İ", "i").replace("I", "ı").lower()


def tr_upper(s: str) -> str:
    return s.replace("i", "İ").replace("ı", "I").upper()


def last_vowel(s: str) -> str | None:
    for c in reversed(s):
        if c in VOWELS:
            return c
    return None


def harmonize(template: str, stem: str) -> str | None:
    """Spell out ``template`` after ``stem``.

    Archiphonemes: ``A`` (a/e), ``I`` (ı/i/u/ü), ``D`` (d/t), ``C`` (c/ç). ``(y)``, ``(n)``,
    ``(s)`` are buffer consonants written only after a vowel. ``K`` is k, or ğ before a vowel.
    Harmony runs left to right, so each vowel agrees with the one before it. Returns None if the
    stem has no vowel; then front unrounded harmony is used (only the verbs ``de-`` and ``ye-``
    reach this, as ``d-iyor``, ``y-iyor``).
    """
    out = ""
    i = 0
    while i < len(template):
        cur = stem + out
        if template.startswith("(", i):
            j = template.index(")", i)
            if cur and cur[-1] in VOWELS:
                out += template[i + 1:j]
            i = j + 1
            continue
        t = template[i]
        if t in "AI":
            v = last_vowel(cur) or "e"
            if t == "A":
                out += "e" if v in FRONT else "a"
            else:
                out += {(False, False): "ı", (True, False): "i", (False, True): "u", (True, True): "ü"}[
                    (v in FRONT, v in ROUNDED)]
        elif t in "DC":
            voiceless = bool(cur) and cur[-1] in VOICELESS
            out += {"D": "td", "C": "çc"}[t][0 if voiceless else 1]
        elif t == "K":
            rest = template[i + 1:]
            rest = rest.removeprefix("(y)")  # a buffer y is never written after k
            out += "ğ" if rest[:1] and (rest[0] in "AI" or rest[0] in VOWELS) else "k"
        else:
            out += t
        i += 1
    return out


# ----- nominal paradigm ------------------------------------------------------------------------------
CASES = ("Nom", "Acc", "Dat", "Loc", "Abl", "Gen", "Ins", "Equ")
POSSESSORS = ("none", "1sg", "2sg", "3sg", "1pl", "2pl", "3pl")
NUMBERS = ("Sing", "Plur")

_POSS = {"1sg": "(I)m", "2sg": "(I)n", "3sg": "(s)I", "1pl": "(I)mIz", "2pl": "(I)nIz", "3pl": "lArI"}
_CASE = {"Nom": "", "Acc": "(y)I", "Dat": "(y)A", "Loc": "DA", "Abl": "DAn", "Gen": "(n)In",
         "Ins": "(y)lA", "Equ": "CA"}
# after a 3rd-person possessive the pronominal n appears: ev-i-n-e, ev-i-n-de, ev-i-n-i
_CASE_AFTER_POSS3 = {"Nom": "", "Acc": "nI", "Dat": "nA", "Loc": "ndA", "Abl": "ndAn", "Gen": "nIn",
                     "Ins": "ylA", "Equ": "ncA"}


def noun_chain(stem: str, number: str, poss: str, case: str) -> str | None:
    """Regular suffix chain for a noun bundle after ``stem``."""
    out = ""
    if number == "Plur":
        out += harmonize("lAr", stem + out) or ""
    if poss != "none":
        if poss == "3pl" and number == "Plur":
            t = "I"  # ev-ler-i: the plural and the 3pl possessor share -lAr
        else:
            t = _POSS[poss]
        cur = stem + out
        if t.startswith("(I)"):
            t = t[3:] if cur[-1:] in VOWELS else "I" + t[3:]
        s = harmonize(t, cur)
        if s is None:
            return None
        out += s
    cur = stem + out
    t = _CASE_AFTER_POSS3[case] if poss in ("3sg", "3pl") else _CASE[case]
    s = harmonize(t, cur)
    if s is None:
        return None
    return out + s


# ----- verbal paradigm -------------------------------------------------------------------------------
# tense/aspect/mood suffix right after the (possibly negated) verb stem
TAMS = {
    "PAST": "DI", "EVID": "mIş", "PROG": "Iyor", "PROG2": "mAktA", "FUT": "(y)AcAK", "AOR_A": "Ar", "AOR_I": "Ir",
    "AOR_R": "r", "NEGAOR": "mAz", "NEC": "mAlI", "COND": "sA", "OPT": "(y)A", "IMP": "",
}
COPULAS = {"none": "", "PST": "(y)DI", "EVID": "(y)mIş", "COND": "(y)sA", "GEN": "DIr"}
PERSONS = ("1sg", "2sg", "3sg", "1pl", "2pl", "3pl", "3pl_pre")
_Z_PERSON = {"1sg": "(y)Im", "2sg": "sIn", "3sg": "", "1pl": "(y)Iz", "2pl": "sInIz", "3pl": "lAr"}
_K_PERSON = {"1sg": "m", "2sg": "n", "3sg": "", "1pl": "k", "2pl": "nIz", "3pl": "lAr"}
# cells whose form is not TAM + person
_SPECIAL = {
    ("NEGAOR", "1sg"): "mAm", ("NEGAOR", "1pl"): "mAyIz",
    ("OPT", "1sg"): "(y)AyIm", ("OPT", "1pl"): "(y)AlIm",
    ("IMP", "3sg"): "sIn", ("IMP", "2pl"): "(y)In", ("IMP", "3pl"): "sInlAr",
}
_NO_COPULA = {"OPT", "IMP"}
PERSON_FEATS = {"1sg": ("1", "Sing"), "2sg": ("2", "Sing"), "3sg": ("3", "Sing"), "1pl": ("1", "Plur"),
                "2pl": ("2", "Plur"), "3pl": ("3", "Plur"), "3pl_pre": ("3", "Plur")}


def _verb_template(tam: str, cop: str, person: str) -> str | None:
    """Template string for one verbal cell, or None if the cell does not exist."""
    if tam in _NO_COPULA:
        if cop != "none" or person == "3pl_pre":
            return None
        if (tam, person) in _SPECIAL:
            return _SPECIAL[(tam, person)]
        # not fused: bare IMP 2sg (no suffix); OPT 3sg (-A, rare and easily confused with the
        # dative) and OPT 2nd/3rd person (archaic)
        return None
    if cop == "none":
        if person == "3pl_pre":
            return None
        if (tam, person) in _SPECIAL:
            return _SPECIAL[(tam, person)]
        base = TAMS[tam]
        persons = _K_PERSON if tam in ("PAST", "COND") else _Z_PERSON
        return base + persons[person]
    if tam == "NEGAOR" and person in ("1sg", "1pl"):
        return None  # gelmezdim exists but is rare and irregular in shape; keep the cell set small
    base = TAMS[tam]
    if cop == "GEN":
        if person == "3sg":
            return base + "DIr"
        if person == "3pl":
            return base + "DIrlAr"
        if person == "3pl_pre":
            return base + "lArDIr"
        return None
    if person == "3pl_pre":
        return base + "lAr" + COPULAS[cop].replace("(y)", "")
    persons = _K_PERSON if cop in ("PST", "COND") else _Z_PERSON
    return base + COPULAS[cop] + persons[person]


def verb_chain(stem: str, tam: str, cop: str, person: str) -> str | None:
    t = _verb_template(tam, cop, person)
    if t is None:
        return None
    return harmonize(t, stem)


# ----- the fixed bijective table ----------------------------------------------------------------------
@dataclass(frozen=True)
class Bundle:
    kind: str  # "N" or "V"
    cells: tuple[str, ...]

    def __str__(self) -> str:
        return f"{self.kind}:{'.'.join(self.cells)}"


NOUN_BUNDLES = [Bundle("N", (n, p, c)) for n in NUMBERS for p in POSSESSORS for c in CASES
                if (n, p, c) != ("Sing", "none", "Nom")]
VERB_BUNDLES = [Bundle("V", (t, c, p)) for t in TAMS for c in COPULAS for p in PERSONS
                if _verb_template(t, c, p) is not None]

# Ending shapes: C1 + harmonizing vowel + C2. C2 is a consonant Turkish allows word-finally; the
# list order below is the frozen assignment order (bundles in the order above take endings in this
# order). Candidates were ranked once by how rarely they end a word in the UD Turkish treebanks
# and the Turkish Bible (scripts/tur_fusion_check.py --rank-endings), so few unfused words look
# like fused ones; regenerate only with a recorded deviation.
_C1 = "bcçdfghjklmnprsştvyz"
_C2 = "çfhklmnprsştyz"


def _all_endings() -> list[str]:
    return [a + v + b for a in _C1 for v in "AI" for b in _C2]


from ._fusion_table import ENDING_ORDER

if sorted(ENDING_ORDER) != sorted(_all_endings()):  # pragma: no cover - guards a hand edit
    raise RuntimeError("_fusion_table.ENDING_ORDER must be a permutation of all CVC endings")

NOUN_ENDINGS: dict[Bundle, str] = dict(zip(NOUN_BUNDLES, ENDING_ORDER))
VERB_ENDINGS: dict[Bundle, str] = dict(zip(VERB_BUNDLES, ENDING_ORDER[len(NOUN_BUNDLES):]))
if len(NOUN_BUNDLES) + len(VERB_BUNDLES) > len(ENDING_ORDER):  # pragma: no cover
    raise RuntimeError("not enough endings for every bundle")
ENDINGS: dict[Bundle, str] = {**NOUN_ENDINGS, **VERB_ENDINGS}
BUNDLE_OF: dict[str, Bundle] = {e: b for b, e in ENDINGS.items()}


def _realizations(template: str) -> list[str]:
    vs = {"A": "ae", "I": "ıiuü"}
    return [template[0] + v + template[2] for v in vs[template[1]]]


REALIZED: dict[str, Bundle] = {r: b for e, b in BUNDLE_OF.items() for r in _realizations(e)}


# ----- flexive variant (second review R1-2): lexically conditioned inflection classes -----------------
# Every noun and verb lemma belongs, by a hash of its lowercased lemma, to one of FLEXIVE_CLASSES inflection
# classes. Class 0 uses the fusionalize table above; class k > 0 uses its own bijective table: a fixed
# seeded permutation of the endings class 0 uses (the rare part of ENDING_ORDER), never the common
# word-final trigrams the ranking left out (lAr, nIn, dIr, mIş, ...), so no class makes a form that looks
# like real Turkish (all 560 endings gave e.g. class 1 gel + PROG2.COND.3pl -> "geller"). Three disjoint
# tables would need 3 x 440 endings of the 560, so the classes share one ending set. The same ending therefore means different
# bundles in different classes (as Latin -is is dative/ablative plural in one declension and genitive
# singular in another), and decoding a word needs its lemma's class: information-preserving given the lemma.
FLEXIVE_CLASSES = 3
FLEXIVE_SALT = "tur-flexive"


def _class_endings(k: int) -> dict[Bundle, str]:
    if k == 0:
        return ENDINGS
    import random

    order = list(ENDING_ORDER[:len(NOUN_BUNDLES) + len(VERB_BUNDLES)])  # the rare part only
    random.Random(f"{FLEXIVE_SALT}-{k}").shuffle(order)
    return dict(zip(NOUN_BUNDLES + VERB_BUNDLES, order))


CLASS_ENDINGS: list[dict[Bundle, str]] = [_class_endings(k) for k in range(FLEXIVE_CLASSES)]
CLASS_REALIZED: list[dict[str, Bundle]] = [{r: b for b, e in t.items() for r in _realizations(e)}
                                           for t in CLASS_ENDINGS]


def inflection_class(stem: str) -> int:
    """Inflection class (0 .. FLEXIVE_CLASSES - 1) of a stem: hash of its lowercased form (apostrophe dropped).

    Keyed on the written stem, not the parser's lemma, so one stem always takes one class (the Bible audit
    found 144 stems whose parser lemmas differed) and the class can be read off the output word itself:
    the stem is everything before the 3-letter ending, so :func:`defuse_flexive` needs no lemma.
    """
    import hashlib

    h = hashlib.sha256(f"{FLEXIVE_SALT}\x00{tr_lower(stem.rstrip(APOSTROPHES))}".encode()).digest()
    return int.from_bytes(h[:4], "big") % FLEXIVE_CLASSES


# ----- analysis of one word ----------------------------------------------------------------------------
def _split_apostrophe(form: str) -> tuple[str, str]:
    """``İsa'nın`` -> (``İsa'``, ``nın``): proper-name suffixes are written after an apostrophe."""
    for k in range(len(form) - 1, 0, -1):
        if form[k] in APOSTROPHES:
            return form[:k + 1], form[k + 1:]
    return "", form


_ALTERNATES = {"t": "td", "k": "kğ", "p": "pb", "ç": "çc", "e": "ei", "a": "aı"}
# what may stand between a verb lemma and its tense suffix: verbalizers (-lA, -lAş, -lAn, -lAt;
# some treebanks lemmatize to the noun root), voice, ability, negation, -(y)Iver
_VERB_DERIV = re.compile(
    r"^(?:l[ae][şnt]?|[ıiuü]?[ln]|[ıiuü]?ş|[dt][ıiuü]r|[ıiuü]?t|[ıiuü]r|[ae]r|y?[ae]bil|y?[ıiuü]ver"
    r"|y?[ae]m[ae]|m[ae]|y?[ae]m|m)*$")
# the inability negative aorist: yap-a-maz, bil-e-mem
_INABILITY = re.compile(r"y?[ae]$")


def _stem_ok(stem: str, lemma: str, verb: bool = False, tam: str = "") -> bool:
    """The stem must be the lemma, up to regular stem changes.

    Nouns: a final consonant change (kitap -> kitab-) or a dropped last-syllable vowel
    (ağız -> ağz-). Verbs: the lemma (final t -> d, e -> i) followed only by voice, ability or
    negation suffixes, or the lemma minus a final vowel before ``-Iyor`` (başla- -> başl-ıyor).
    Without a lemma, any stem with a vowel passes.
    """
    lemma = tr_lower(lemma)
    if not lemma or lemma == "_" or not all(c in LETTERS for c in lemma):
        return last_vowel(stem) is not None
    if not verb:
        if last_vowel(stem) is None or len(stem) < len(lemma) - 1:
            return False
        k = 0
        while k < min(len(stem), len(lemma)) and stem[k] == lemma[k]:
            k += 1
        return k >= len(lemma) - 2 and k >= 1
    n = len(lemma)
    if stem[:n - 1] != lemma[:n - 1]:
        return False
    if len(stem) == n - 1:
        return lemma[-1] in VOWELS
    if stem[n - 1] not in _ALTERNATES.get(lemma[-1], lemma[-1]):
        return False
    rest = stem[n:]
    if tam == "NEGAOR" and _INABILITY.search(rest):
        rest = _INABILITY.sub("", rest)
    return bool(_VERB_DERIV.match(rest))


def _noun_bundle(feats: dict[str, str]) -> Bundle | None:
    number = feats.get("Number", "Sing")
    case = feats.get("Case", "Nom")
    if number not in NUMBERS or case not in CASES:
        return None
    pp, pn = feats.get("Person[psor]"), feats.get("Number[psor]")
    if pp is None:
        poss = "none"
    else:
        poss = f"{pp}{'pl' if pn == 'Plur' else 'sg'}"
        if poss not in POSSESSORS:
            return None
    if (number, poss, case) == ("Sing", "none", "Nom"):
        return None
    return Bundle("N", (number, poss, case))


def analyze_noun(form: str, feats: dict[str, str], lemma: str = "_") -> tuple[str, Bundle] | None:
    """(original stem prefix, bundle) if the noun's chain matches its features exactly."""
    b = _noun_bundle(feats)
    if b is None:
        return None
    head, body = _split_apostrophe(form)
    low = tr_lower(body)
    if not low or any(c not in LETTERS for c in low):
        return None
    number, poss, case = b.cells
    if head:  # İsa'nın: everything after the apostrophe is the chain
        base = tr_lower(head.rstrip(APOSTROPHES))
        if last_vowel(base) is not None and noun_chain(base, number, poss, case) == low:
            return head, b
        return None
    for k in range(1, len(low)):  # shortest stem first = longest regular chain
        stem = low[:k]
        chain = noun_chain(stem, number, poss, case)
        if chain and stem + chain == low and _stem_ok(stem, lemma):
            return form[:k], b
    return None


def _verb_person_ok(feats: dict[str, str], person: str) -> bool:
    if "Person" not in feats:
        return True
    p, n = PERSON_FEATS[person]
    return feats.get("Person") == p and feats.get("Number", n) == n


def analyze_verb(form: str, feats: dict[str, str], lemma: str = "_") -> tuple[str, Bundle] | None:
    """(stem prefix, bundle) for a finite verb: longest regular chain that agrees on person."""
    if feats.get("VerbForm") in ("Part", "Conv", "Vnoun", "Ger"):
        return None
    low = tr_lower(form)
    if not low or any(c not in LETTERS for c in low):
        return None
    best: tuple[int, int, Bundle] | None = None
    for order, b in enumerate(VERB_BUNDLES):
        tam, cop, person = b.cells
        if not _verb_person_ok(feats, person):
            continue
        for k in range(1, len(low)):
            stem = low[:k]
            if best is not None and len(low) - k < best[0]:
                break
            chain = verb_chain(stem, tam, cop, person)
            if chain is None or stem + chain != low or not chain:
                continue
            if not _stem_ok(stem, lemma, verb=True, tam=tam):
                continue
            if len(stem) < len(tr_lower(lemma)) and tam != "PROG" and lemma != "_":
                continue  # only -Iyor eats a stem-final vowel
            key = (len(chain), -order)
            if best is None or key > (best[0], -best[1]):
                best = (len(chain), order, b)
            break
    if best is None:
        return None
    return form[:len(low) - best[0]], best[2]


def fuse_word(stem: str, bundle: Bundle, upper: bool = False, cls: int = 0) -> str:
    """``stem`` + the bundle's ending in inflection class ``cls`` (0 = the fusionalize table), harmonized."""
    harm = tr_lower(stem.rstrip(APOSTROPHES))
    ending = harmonize(CLASS_ENDINGS[cls][bundle], harm)
    assert ending is not None
    return stem + (tr_upper(ending) if upper else ending)


def defuse(word: str, cls: int = 0) -> str:
    """Invert :func:`fuse_word` on a single word: restore the regular Turkish chain.

    ``cls`` is the inflection class of the word's lemma (always 0 for fusionalize). Words that do not end
    in a known ending (with the right harmony) are returned unchanged.
    """
    head, _ = _split_apostrophe(word)
    low = tr_lower(word)
    if len(low) < 4 and not head:
        return word
    tail = low[-3:]
    b = CLASS_REALIZED[cls].get(tail)
    if b is None:
        return word
    stem = word[:-3]
    harm = tr_lower(stem.rstrip(APOSTROPHES))
    if not (last_vowel(harm) or harm in ("d", "y")) or harmonize(CLASS_ENDINGS[cls][b], harm) != tail:
        return word
    chain = noun_chain(harm, *b.cells) if b.kind == "N" else verb_chain(harm, *b.cells)
    if chain is None:
        return word
    upper = word[-3:].isupper()
    return stem + (tr_upper(chain) if upper else chain)


# ----- sentence-level transform -------------------------------------------------------------------------
@dataclass
class FusionStats:
    nouns_in_scope: int = 0
    nouns_fused: int = 0
    verbs_in_scope: int = 0
    verbs_fused: int = 0
    roundtrip_errors: int = 0
    bundles: Counter = field(default_factory=Counter)
    uncovered: Counter = field(default_factory=Counter)
    # flexive: inflection classes seen with each surface stem (the fused word minus its 3-letter ending)
    stem_classes: dict[str, set[int]] = field(default_factory=dict)

    def add(self, other: FusionStats) -> None:
        for k in ("nouns_in_scope", "nouns_fused", "verbs_in_scope", "verbs_fused", "roundtrip_errors"):
            setattr(self, k, getattr(self, k) + getattr(other, k))
        self.bundles.update(other.bundles)
        self.uncovered.update(other.uncovered)
        for stem, cls in other.stem_classes.items():
            self.stem_classes.setdefault(stem, set()).update(cls)

    def as_dict(self, top: int = 30) -> dict:
        return {
            "nouns_in_scope": self.nouns_in_scope, "nouns_fused": self.nouns_fused,
            "noun_coverage": round(self.nouns_fused / self.nouns_in_scope, 4) if self.nouns_in_scope else None,
            "verbs_in_scope": self.verbs_in_scope, "verbs_fused": self.verbs_fused,
            "verb_coverage": round(self.verbs_fused / self.verbs_in_scope, 4) if self.verbs_in_scope else None,
            "roundtrip_errors": self.roundtrip_errors,
            "bundles_used": len(self.bundles),
            "top_bundles": [[str(b), n] for b, n in self.bundles.most_common(top)],
            "top_uncovered": [[w, n] for w, n in self.uncovered.most_common(top)],
        }


def _verb_in_scope(feats: dict[str, str]) -> bool:
    """Finite verbs with a non-empty ending (bare 2sg imperatives have none)."""
    if feats.get("VerbForm") in ("Part", "Conv", "Vnoun", "Ger") or "Person" not in feats:
        return False
    return not ("Imp" in feats.get("Mood", "") and feats.get("Person") == "2" and feats.get("Number") == "Sing")


def _clitic_aux(sent: Sentence, i: int) -> int | None:
    """Index of an AUX written together with word ``i`` (one multi-word token), if it is a leaf."""
    w = sent.words[i]
    if i + 1 >= len(sent.words) or w.space_after:
        return None
    nxt = sent.words[i + 1]
    if nxt.upos != "AUX" or any(x.head == nxt.id for x in sent.words):
        return None
    if not all(c.isalpha() for c in nxt.form):
        return None
    return i + 1


def fusionalize(sent: Sentence, stats: FusionStats | None = None, flexive: bool = False) -> Sentence:
    """Fuse every regular noun and finite-verb suffix chain in ``sent`` (see module docstring).

    With ``flexive`` the ending comes from the table of the stem's inflection class (:func:`inflection_class`).
    """
    st = stats if stats is not None else FusionStats()
    forms: dict[int, str] = {}
    drop: set[int] = set()
    for i, w in enumerate(sent.words):
        if w.id in drop:
            continue
        if w.upos in ("NOUN", "PROPN") and _noun_bundle(w.feats) is not None:
            st.nouns_in_scope += 1
            res = analyze_noun(w.form, w.feats, w.lemma)
            if res is None:
                st.uncovered[f"N {w.form}"] += 1
                continue
            stem, b = res
            cls = inflection_class(stem) if flexive else 0
            new = fuse_word(stem, b, upper=len(w.form) > 1 and w.form.isupper(), cls=cls)
            st.nouns_fused += 1
        elif w.upos == "VERB":
            j = _clitic_aux(sent, i)
            form, feats = w.form, dict(w.feats)
            if j is not None:  # gel-iyor + du-m split into two words by the treebank: analyse together
                aux = sent.words[j]
                form = w.form + aux.form
                feats.pop("VerbForm", None)
                for k in ("Person", "Number"):
                    if k in aux.feats:
                        feats[k] = aux.feats[k]
            if not _verb_in_scope(feats):
                continue
            st.verbs_in_scope += 1
            res = analyze_verb(form, feats, w.lemma)
            if res is None:
                st.uncovered[f"V {form}"] += 1
                continue
            stem, b = res
            cls = inflection_class(stem) if flexive else 0
            new = fuse_word(stem, b, upper=len(form) > 1 and form.isupper(), cls=cls)
            st.verbs_fused += 1
            if j is not None:
                drop.add(sent.words[j].id)
                form_orig = form
            else:
                form_orig = w.form
            if defuse(new, cls) != form_orig:
                st.roundtrip_errors += 1
            if flexive:
                st.stem_classes.setdefault(tr_lower(stem), set()).add(cls)
            forms[w.id] = new
            st.bundles[b] += 1
            continue
        else:
            continue
        if defuse(new, cls) != w.form:
            st.roundtrip_errors += 1
        if flexive:
            st.stem_classes.setdefault(tr_lower(stem), set()).add(cls)
        forms[w.id] = new
        st.bundles[b] += 1
    if not forms:
        return sent
    out = sent.copy()
    for wid, f in forms.items():
        out.word(wid).form = f
    if drop:
        for wid in drop:  # the fused verb takes over the dropped clitic's spacing
            out.word(wid - 1).space_after = out.word(wid).space_after
            if wid < len(out.words):
                out.word(wid + 1).space_before = out.word(wid).space_after
        out = out.without(drop)
    return out


def defuse_flexive(word: str) -> str:
    """Invert the flexive transform on one word: the class comes from the stem (all but the last 3 letters)."""
    return defuse(word, inflection_class(word[:-3])) if len(word) > 3 else word


def flexivize(sent: Sentence, stats: FusionStats | None = None) -> Sentence:
    """Fusionalize with lexically conditioned inflection classes (tur-cf-flexive, second review R1-2)."""
    return fusionalize(sent, stats, flexive=True)


def fusion_stats(sents: Iterable[Sentence]) -> FusionStats:
    st = FusionStats()
    for s in sents:
        fusionalize(s, st)
    return st


def corpus_report(sents: Iterable[Sentence], flexive: bool = False) -> dict:
    """Coverage plus a type-level injectivity check over a whole corpus.

    ``output_types_with_several_sources`` counts fused word types (lowercased) that come from
    more than one source type, and ``fused_types_also_unchanged`` fused types that also occur as
    an unchanged word elsewhere. Both 0 means the text can be mapped back word by word.
    """
    st = FusionStats()
    sources: dict[str, set[str]] = {}
    unchanged: set[str] = set()
    for s in sents:
        out = fusionalize(s, st, flexive=flexive)
        if out is s:
            unchanged.update(tr_lower(w.form) for w in s.words)
            continue
        changed = {w.orig_id for w in out.words if w.form != s.word(w.orig_id).form}
        unchanged.update(tr_lower(w.form) for w in out.words if w.orig_id not in changed)
        by_orig = {w.orig_id: w for w in s.words}
        for w in out.words:
            src = by_orig.get(w.orig_id)
            if src is None or src.form == w.form:
                continue
            nxt = by_orig.get((w.orig_id or 0) + 1)
            original = src.form
            if nxt is not None and not any(x.orig_id == nxt.orig_id for x in out.words):
                original += nxt.form  # a clitic auxiliary merged into the verb
            sources.setdefault(tr_lower(w.form), set()).add(tr_lower(original))
    d = st.as_dict()
    d["fused_output_types"] = len(sources)
    d["output_types_with_several_sources"] = sum(len(v) > 1 for v in sources.values())
    d["several_source_examples"] = sorted([k, sorted(v)] for k, v in sources.items() if len(v) > 1)[:20]
    both = sorted(set(sources) & unchanged)
    d["fused_types_also_unchanged"] = len(both)
    d["also_unchanged_examples"] = [[k, sorted(sources[k])] for k in both[:20]]
    if flexive:
        # The round-trip check is given the true class (from the lemma, which the text does not show).
        # The class is recoverable from the surface iff every surface stem (fused word minus its ending,
        # which always has 3 letters) carries one class in the whole corpus: then stem -> class, read off
        # the text, plus the class table decodes every fused word.
        several = sorted(k for k, v in st.stem_classes.items() if len(v) > 1)
        d["surface_stems"] = len(st.stem_classes)
        d["stems_with_several_classes"] = len(several)
        d["several_class_examples"] = [[k, sorted(st.stem_classes[k])] for k in several[:20]]
    return d


def table_rows() -> list[tuple[str, str]]:
    """(bundle, ending) rows of the fixed table, for the paper appendix."""
    return [(str(b), e) for b, e in ENDINGS.items()]


__all__ = [
    "CLASS_ENDINGS",
    "ENDINGS",
    "FLEXIVE_CLASSES",
    "Bundle",
    "FusionStats",
    "analyze_noun",
    "analyze_verb",
    "corpus_report",
    "defuse",
    "defuse_flexive",
    "flexivize",
    "fuse_word",
    "fusion_stats",
    "fusionalize",
    "inflection_class",
    "noun_chain",
    "table_rows",
    "verb_chain",
]
