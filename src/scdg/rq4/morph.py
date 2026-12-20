"""Extra tree-level transforms used only by RQ4.

``regularize_en``
    Removes irregular inflection from English: every past-tense verb, plural noun and comparative/superlative
    adjective is re-spelled from its lemma with the regular suffix (went -> goed, mice -> mouses,
    better -> gooder). Information-preserving: lemma and features are unchanged. Motivation: irregularity
    raises surprisal (Mayer Martins et al., ACL 2026), so it is a natural candidate for a "machine-friendly"
    engineered variant.

French "creolization" ladder (``fr_*``)
    Five single-feature steps that move French grammar toward Haitian Creole while keeping French vocabulary and
    spelling. Stacked in ``CREOLE_LADDER`` order they give "creolized French", the within-corpus control for the
    Haitian Creole vs French comparison (see ``counterfactual/haitian_creole_vs_french.md``). They are
    approximations of Haitian grammar, not a model of it, and each step is documented with the feature it changes.

All functions are ``Sentence -> Sentence`` (see ``scdg.rq4.types``) and deterministic.
"""
from __future__ import annotations

from dataclasses import replace
from itertools import count

from .types import Sentence, Word, rebuild

# --------------------------------------------------------------------------------------------------------------
# helpers


def _match_case(template: str, new: str) -> str:
    if template[:1].isupper() and new:
        return new[:1].upper() + new[1:]
    return new


_VOWELS = set("aeiou")


def _regular_past(lemma: str) -> str:
    if lemma.endswith("e"):
        return lemma + "d"
    if len(lemma) > 1 and lemma.endswith("y") and lemma[-2] not in _VOWELS:
        return lemma[:-1] + "ied"
    return lemma + "ed"


def _regular_plural(lemma: str) -> str:
    if lemma.endswith(("s", "x", "z", "ch", "sh")):
        return lemma + "es"
    if len(lemma) > 1 and lemma.endswith("y") and lemma[-2] not in _VOWELS:
        return lemma[:-1] + "ies"
    return lemma + "s"


def _regular_degree(lemma: str, degree: str) -> str:
    suffix = "er" if degree == "Cmp" else "est"
    if lemma.endswith("e"):
        return lemma + suffix[1:]
    if len(lemma) > 1 and lemma.endswith("y") and lemma[-2] not in _VOWELS:
        return lemma[:-1] + "i" + suffix
    return lemma + suffix


def _children(sent: Sentence, head_id: int) -> list:
    return [w for w in sent.words if w.head == head_id]


def _subtree_ids(sent: Sentence, root_id: int) -> set[int]:
    ids, frontier = {root_id}, [root_id]
    while frontier:
        h = frontier.pop()
        for w in sent.words:
            if w.head == h and w.id not in ids:
                ids.add(w.id)
                frontier.append(w.id)
    return ids


def _new_word(template: Word, new_id: int, form: str, upos: str, deprel: str, head: int) -> Word:
    return replace(
        template,
        id=new_id,
        form=form,
        lemma=form.lower(),
        upos=upos,
        xpos="_",
        feats={},
        head=head,
        deprel=deprel,
        orig_id=None,
        space_after=True,
    )


def _edit(
    sent: Sentence,
    words: list,
    drop: set[int] | frozenset = frozenset(),
    before: dict[int, list[Word]] | None = None,
    after: dict[int, list[Word]] | None = None,
) -> Sentence:
    """One edit pass over ``words`` (all ids are pre-edit ids).

    Removes ``drop`` (dependents re-attach to the nearest surviving ancestor), inserts new words before/after the
    word with the given id, then renumbers. Inserted words must carry fresh negative ids.
    """
    before, after = before or {}, after or {}
    by_id = {w.id: w for w in words}

    def surviving(h: int) -> int:
        while h in drop:
            h = by_id[h].head
        return h

    moved = {m.id for ms in list(before.values()) + list(after.values()) for m in ms}
    out = []
    for w in words:
        out.extend(before.get(w.id, []))
        if w.id not in drop and w.id not in moved:
            out.append(replace(w, head=surviving(w.head)))
        out.extend(after.get(w.id, []))
    return rebuild(_respace(words, out), sent)


_CLOSING = {".", ",", ";", ":", "!", "?", ")", "]", "»", "…"}


def _respace(old: list, new: list) -> list:
    """Keep spacing and sentence-initial capitals sensible after words were added, removed or moved.

    A word gets ``space_after=False`` exactly when the word now after it is closing punctuation that had no
    space before it originally; a word that lost its no-space neighbour gets a space back. If the first word
    changed, the new first word is capitalized and a moved former first word (not a proper noun) is lowercased.
    """
    nsb = {w.id for i, w in enumerate(old) if i and w.form in _CLOSING and not old[i - 1].space_after}
    glued = {old[i - 1].id for i, w in enumerate(old) if i and w.id in nsb}
    fixed = []
    for i, w in enumerate(new):
        nxt = new[i + 1] if i + 1 < len(new) else None
        if nxt is not None and nxt.id in nsb:
            w = replace(w, space_after=False)
        elif w.id in glued or (not w.space_after and nxt is not None and w.form in _CLOSING):
            w = replace(w, space_after=True)
        fixed.append(w)
    if old and new and old[0].form[:1].isupper() and fixed[0].id != old[0].id:
        fixed[0] = replace(fixed[0], form=fixed[0].form[:1].upper() + fixed[0].form[1:])
        for i, w in enumerate(fixed[1:], 1):
            if w.id == old[0].id and w.upos != "PROPN":
                fixed[i] = replace(w, form=w.form[:1].lower() + w.form[1:])
    return fixed


# --------------------------------------------------------------------------------------------------------------
# English


def regularize_en(sent: Sentence) -> Sentence:
    """Re-spell irregular English inflection with regular suffixes (lemma and features unchanged)."""
    words = []
    for w in sent.words:
        f, lemma, new = w.feats, w.lemma.lower(), None
        if w.upos == "VERB" and lemma not in ("be", "_") and f.get("Tense") == "Past":
            new = _regular_past(lemma)
        elif w.upos == "NOUN" and f.get("Number") == "Plur" and lemma != "_":
            new = _regular_plural(lemma)
        elif w.upos == "ADJ" and f.get("Degree") in ("Cmp", "Sup") and lemma != "_" and w.form.lower() not in (
            "more",
            "most",
        ):
            new = _regular_degree(lemma, f["Degree"])
        words.append(replace(w, form=_match_case(w.form, new)) if new else w)
    return replace(sent, words=words)


# --------------------------------------------------------------------------------------------------------------
# French -> creole-like ladder

# Strong (tonic) pronouns: the French sources of the Haitian Creole pronouns (moi > mwen, toi > ou, lui > li,
# nous > nou, vous > nou/ou, eux > yo).
_STRONG = {
    ("1", "Sing"): "moi",
    ("2", "Sing"): "toi",
    ("3", "Sing"): "lui",
    ("1", "Plur"): "nous",
    ("2", "Plur"): "vous",
    ("3", "Plur"): "eux",
}


def _strong(w: Word) -> str | None:
    return _STRONG.get((w.feats.get("Person", ""), w.feats.get("Number", "")))


def fr_pronouns(sent: Sentence) -> Sentence:
    """Invariant pronouns: subject and object clitics become strong pronouns; object pronouns follow the verb.

    Haitian Creole has one pronoun form per person/number and puts object pronouns after the verb.
    Reflexive ``se`` is left in place (it has no person-specific strong form).
    """
    moves: dict[int, list[Word]] = {}
    words = []
    for w in sent.words:
        if w.upos == "PRON" and w.feats.get("PronType") == "Prs" and w.feats.get("Reflex") != "Yes":
            strong = _strong(w)
            if strong is None:
                words.append(w)
                continue
            nw = replace(w, form=_match_case(w.form, strong) if w.deprel.startswith("nsubj") else strong,
                         space_after=True)
            if w.deprel in ("obj", "iobj") and w.id < w.head:
                moves.setdefault(w.head, []).append(nw)
                continue
            words.append(nw)
        else:
            words.append(w)
    return _edit(sent, words, after=moves)


def fr_verb_tma(sent: Sentence) -> Sentence:
    """Verbs lose person/number/tense inflection; tense-mood-aspect (TMA) becomes preverbal particles.

    The finite verb (or past participle of a compound tense) is replaced by its infinitive lemma. Past and
    compound past -> particle ``té`` (from été, Haitian *te*); imperfect -> ``té après`` (Haitian *t ap*);
    future -> ``va``; conditional -> ``té va`` (Haitian *ta*). Tense auxiliaries avoir/être (deprel ``aux``) are
    removed; passive auxiliaries (``aux:pass``) and the copula are left to other steps.
    """
    fresh = count(-1, -1)
    inserts: dict[int, list[Word]] = {}
    drop: set[int] = set()
    new_words = []
    for w in sent.words:
        if w.upos != "VERB" or w.lemma in ("_", ""):
            new_words.append(w)
            continue
        f = w.feats
        aux = [c for c in _children(sent, w.id) if c.deprel == "aux" and c.lemma in ("avoir", "être")]
        particles: list[str] = []
        if aux and f.get("VerbForm") == "Part":
            # passé composé / plus-que-parfait: drop the tense auxiliary, mark anterior with one particle
            drop.update(a.id for a in aux)
            particles = ["té"]
        elif f.get("VerbForm") == "Fin":
            mood, tense = f.get("Mood"), f.get("Tense")
            if mood == "Cnd":
                particles = ["té", "va"]
            elif tense == "Past":
                particles = ["té"]
            elif tense == "Imp":
                particles = ["té", "après"]
            elif tense == "Fut":
                particles = ["va"]
        else:
            new_words.append(w)
            continue
        if particles:
            # particles go before the verb's preverbal clitics/auxiliaries so negation can precede them
            preverbal = [c.id for c in _children(sent, w.id) if c.id < w.id
                         and c.deprel in ("aux", "aux:pass", "expl", "expl:pv")]
            anchor = min(preverbal + [w.id])
            new = [_new_word(w, next(fresh), p, "AUX", "aux:tma", w.id) for p in particles]
            inserts.setdefault(anchor, []).extend(new)
            # the verb's form is the lemma; keep sentence-initial capitals on the first particle instead
            if anchor == w.id and w.form[:1].isupper():
                new[0] = replace(new[0], form=_match_case(w.form, new[0].form))
                w = replace(w, form=w.lemma)
            else:
                w = replace(w, form=_match_case(w.form, w.lemma))
        else:
            w = replace(w, form=_match_case(w.form, w.lemma))
        new_words.append(w)
    return _edit(sent, new_words, drop, before=inserts)


def fr_negation(sent: Sentence) -> Sentence:
    """Single preverbal negator: ``ne``/``n'`` is dropped and ``pas`` moves before the verb complex.

    Haitian Creole marks negation once, with *pa* before the TMA particles and the verb.
    """
    drop = {w.id for w in sent.words if w.lemma == "ne"}
    before: dict[int, list[Word]] = {}
    for neg in [w for w in sent.words if w.lemma == "pas" and w.deprel == "advmod"]:
        verb_complex = [neg.head] + [
            c.id for c in _children(sent, neg.head)
            if c.id < neg.head and c.id not in drop and c.upos in ("AUX", "PRON")
            and c.deprel in ("aux", "aux:tma", "aux:pass", "cop", "expl", "expl:pv", "obj", "iobj")
        ]
        start = min(verb_complex)
        if neg.id < start:
            continue
        before.setdefault(start, []).append(neg)
    return _edit(sent, list(sent.words), drop, before=before)


def fr_invariant_np(sent: Sentence) -> Sentence:
    """Invariant noun phrases: no gender/number agreement, postposed definite marker.

    Nouns and adjectives take their lemma (masculine singular). Definite articles are removed and a postposed
    determiner is added after the noun phrase: ``là`` (singular; Haitian *la*) or ``eux`` (plural; Haitian *yo*).
    Indefinite ``une`` -> ``un``; plural indefinite/partitive ``des`` is removed. Possessive determiners become a
    postposed strong pronoun (mon livre -> livre moi; Haitian *liv mwen*).
    """
    fresh = count(-1, -1)
    drop: set[int] = set()
    after: dict[int, list[Word]] = {}
    words = {w.id: w for w in sent.words}
    for w in sent.words:
        if w.upos != "DET" or w.deprel != "det":
            continue
        noun = words.get(w.head)
        if noun is None or noun.upos not in ("NOUN", "PROPN", "ADJ"):
            continue
        f = w.feats
        if f.get("Poss") == "Yes":
            marker = _STRONG.get((f.get("Person", ""), f.get("Number[psor]", f.get("Number", ""))))
        elif f.get("PronType") == "Art" and f.get("Definite") == "Def":
            marker = "eux" if f.get("Number") == "Plur" else "là"
        elif f.get("PronType") == "Art" and f.get("Definite") == "Ind":
            if f.get("Number") == "Plur":
                drop.add(w.id)
            continue
        else:
            continue
        drop.add(w.id)
        if marker:
            last = max(_subtree_ids(sent, noun.id) - {w.id})
            after.setdefault(last, []).append(_new_word(w, next(fresh), marker, "DET", "det", noun.id))
    new = []
    for w in sent.words:
        if w.upos in ("NOUN", "ADJ") and w.lemma not in ("_", ""):
            w = replace(w, form=_match_case(w.form, w.lemma))
        elif w.upos == "DET" and w.feats.get("Definite") == "Ind" and w.form.lower() == "une":
            w = replace(w, form=_match_case(w.form, "un"))
        new.append(w)
    return _edit(sent, new, drop, after=after)


def fr_zero_copula(sent: Sentence) -> Sentence:
    """Zero copula before adjectival predicates in the present (il est grand -> il grand; Haitian *li gran*).

    Only present-tense copulas are removed, so no tense information is lost; past copulas are left for
    ``fr_verb_tma``-style marking in a later version.
    """
    words = {w.id: w for w in sent.words}
    drop = {
        w.id
        for w in sent.words
        if w.deprel == "cop" and w.lemma == "être" and w.feats.get("Tense", "Pres") == "Pres" and words.get(w.head) is not None and words[w.head].upos == "ADJ"
    }
    return _edit(sent, list(sent.words), drop) if drop else sent


CREOLE_LADDER = ["fr_invariant_np", "fr_pronouns", "fr_zero_copula", "fr_verb_tma", "fr_negation"]

RQ4_TRANSFORMS = {
    "regularize_en": regularize_en,
    "fr_invariant_np": fr_invariant_np,
    "fr_pronouns": fr_pronouns,
    "fr_zero_copula": fr_zero_copula,
    "fr_verb_tma": fr_verb_tma,
    "fr_negation": fr_negation,
}
