"""Pronoun dropping: remove personal subject pronouns (pro-drop on).

English (no pro-drop) gets full pro-drop. Hindi already drops subjects that context recovers; its
variant drops the rest. The opposite direction for Hindi (inserting the dropped pronouns) was
tried and abandoned: on the Hindi treebank most subject-less clauses are existential, passive,
dative-subject or light-verb clauses where no pronoun is missing, so insertion was mostly wrong.
"""

from __future__ import annotations

from .sentence import Sentence, Word

SUBJECT_RELS = {"nsubj"}
DROPPABLE_CHILD_RELS = {"case"}  # "उस ने": the pronoun goes together with its ergative marker


# relative, interrogative and indefinite pronouns that some treebanks tag PronType=Prs
NOT_PERSONAL = {
    "जो", "जिस", "जिन", "कौन", "क्या", "कोई", "कुछ", "सब", "स्वयं", "खुद", "आपस",
    "who", "whom", "which", "that", "what", "whoever", "whatever",
}


def _personal(w: Word) -> bool:
    if w.upos != "PRON" or w.lemma.lower() in NOT_PERSONAL or w.form.lower() in NOT_PERSONAL:
        return False
    pt = w.feats.get("PronType")
    if pt is not None:
        return pt == "Prs" and w.feats.get("Reflex") != "Yes" and w.feats.get("Poss") != "Yes"
    return True  # some models leave PronType out on personal pronouns


def prodrop(sent: Sentence) -> Sentence:
    """Drop every personal-pronoun subject (with its case marker), in every clause.

    Kept: expletives (``expl``), relative/interrogative/demonstrative pronouns, and pronouns with
    dependents other than a case marker (e.g. "he and I").
    """
    cm = sent.children_map()
    drop: set[int] = set()
    for w in sent:
        if w.base_rel not in SUBJECT_RELS or not _personal(w):
            continue
        kids = [sent.word(c) for c in cm[w.id]]
        if any(k.base_rel not in DROPPABLE_CHILD_RELS or cm[k.id] for k in kids):
            continue
        drop.add(w.id)
        drop.update(k.id for k in kids if k.base_rel == "case")
    if not drop:
        return sent
    return sent.without(drop)
