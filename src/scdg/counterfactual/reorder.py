"""Word-order transforms: core argument order (S, O, V), verb-final order, adposition / relative-clause order.

These are narrow interventions: clause transforms permute only the S, O and V blocks, and the
head-direction bundles move only adpositions and relative clauses (not genitives or adjectives).

All reorderings use one recursive linearizer. Each head word and the subtrees of its dependents form
"units"; an ``arrange`` rule may permute the units of a head, and every subtree is then linearized
recursively. A rule that changes nothing leaves the sentence untouched, and words the rule did not
move keep their source positions (non-projective subtrees are not made contiguous).

Clause order is in the spirit of Ravfogel, Goldberg and Linzen (2019, "Studying the inductive biases
of RNNs by generating synthetic variants of natural languages"): within each clause the subject (S),
object (O) and verb (V) blocks are put in the target order. Material before the first and after the
last of these stays in place (conjunctions, subordinators, sentence adverbs, trailing obliques,
final punctuation). Material in between travels with a neighbouring block: introducing function
words (case, mark, cc) with the block after them, everything else with the block before it.
"""

from __future__ import annotations

from collections.abc import Callable

from .sentence import Sentence, Word

Unit = tuple[str, int]  # ("H", head_id) or ("D", dependent_id)
Arrange = Callable[[Sentence, int, list[Unit], dict[int, list[int]]], list[Unit]]

SUBJ_RELS = {"nsubj", "csubj"}
OBJ_RELS = {"obj", "iobj"}
VERB_COMPLEX_RELS = {"aux", "cop"}
# dependents that stay inside a nominal predicate ("the king of Israel" in "he was the king of Israel")
NOMINAL_INTERNAL = {
    "det", "amod", "nmod", "nummod", "case", "compound", "flat", "fixed", "clf", "appos", "acl",
}
FORWARD_RELS = {"case", "mark", "cc"}
NEG_LEMMAS = {"not", "n't", "never", "नहीं", "न", "मत"}
WH_TYPES = {"Rel", "Int"}


def linearize(sent: Sentence, arrange: Arrange) -> tuple[Sentence, bool]:
    """Apply ``arrange`` at every head; return (new sentence, whether anything moved).

    Only what a rule moves changes place. A subtree in which no rule fired keeps its words in source
    order (so a non-projective subtree is not made contiguous), and below a head whose own units
    were left in place, a rearranged dependent subtree is written back into the positions its words
    held, so the words around it, including crossing arcs, stay where they were.
    """
    cm = sent.children_map()
    submin: dict[int, int] = {}

    def smin(x: int) -> int:
        if x not in submin:
            submin[x] = min([x] + [smin(c) for c in cm[x]])
        return submin[x]

    def in_place(ids: list[int], kids: list[tuple[list[int], bool]]) -> tuple[list[int], bool]:
        """Source order of ``ids``, with each rearranged kid's words permuted within its own slots."""
        out = sorted(ids)
        pos = {x: i for i, x in enumerate(out)}
        moved = False
        for kid, kid_moved in kids:
            if kid_moved:
                moved = True
                for slot, x in zip(sorted(pos[y] for y in kid), kid):
                    out[slot] = x
        return out, moved

    def lin(h: int) -> tuple[list[int], bool]:
        units: list[Unit] = [("H", h)] + [("D", c) for c in cm[h]]
        units.sort(key=lambda u: u[1] if u[0] == "H" else smin(u[1]))
        new = arrange(sent, h, units, cm)
        kids = {x: lin(x) for kind, x in units if kind == "D"}
        if new != units:  # the rule moved units of this head: write them in the new order
            out: list[int] = []
            for kind, x in new:
                out.extend([x] if kind == "H" else kids[x][0])
            return out, True
        return in_place([h] + [y for kid, _ in kids.values() for y in kid], list(kids.values()))

    roots = [lin(r) for r in sorted(cm[0], key=smin)]
    order, changed = in_place([y for kid, _ in roots for y in kid], roots)
    if not changed:
        return sent, False
    return sent.reordered(order), True


# ----- clause order ------------------------------------------------------------------------------
def _is_neg(w: Word) -> bool:
    return w.feats.get("Polarity") == "Neg" or w.lemma.lower() in NEG_LEMMAS or w.form.lower() in NEG_LEMMAS


def clause_roles(sent: Sentence, h: int, units: list[Unit], cm: dict[int, list[int]]) -> list[str] | None:
    """Label each unit of head ``h`` as "S", "O", "V" or "-" (other); None if ``h`` is not a clause."""
    head = sent.word(h)
    kids = [sent.word(c) for c in cm[h]]
    rels = {k.base_rel for k in kids}
    has_cop = "cop" in rels
    is_clause = head.upos in ("VERB", "AUX") or has_cop or bool(rels & (SUBJ_RELS | OBJ_RELS))
    if not is_clause:
        return None
    roles = []
    for kind, x in units:
        if kind == "H":
            roles.append("O" if has_cop else "V")
            continue
        d = sent.word(x)
        rel = d.base_rel
        wh = d.feats.get("PronType") in WH_TYPES or any(
            sent.word(c).feats.get("PronType") in WH_TYPES and sent.word(c).base_rel == "det" for c in cm[x]
        )
        if rel in SUBJ_RELS and not wh:
            roles.append("S")
        elif rel in OBJ_RELS and not has_cop and not wh:
            roles.append("O")
        elif rel in VERB_COMPLEX_RELS or d.deprel == "compound:prt" or rel == "advmod" and _is_neg(d) and not cm[x]:
            roles.append("V")
        elif rel in ("case", "mark") and head.upos == "VERB" and x > h and not has_cop:
            roles.append("V")  # Hindi verbal noun + postposition (लिखने का, निपटने के लिए)
        elif rel == "compound" and head.upos == "VERB":
            roles.append("V")  # Hindi conjunct verbs: noun + light verb move together
        elif has_cop and rel in NOMINAL_INTERNAL:
            roles.append("O")  # part of the nominal predicate
        else:
            roles.append("-")
    return roles


def clause_order(target: str) -> Arrange:
    """Arrange rule that puts S, O and V of every clause into ``target`` order (e.g. "SOV")."""
    target = target.upper()
    if sorted(target) != ["O", "S", "V"]:
        raise ValueError(f"bad target order {target!r}")

    def arrange(sent: Sentence, h: int, units: list[Unit], cm: dict[int, list[int]]) -> list[Unit]:
        roles = clause_roles(sent, h, units, cm)
        if roles is None:
            return units
        idx = [i for i, r in enumerate(roles) if r != "-"]
        if not idx:
            return units
        first, last = idx[0], idx[-1]
        # Units between the first and last role unit travel with a neighbouring role block, so
        # each block moves as one contiguous piece: function words that introduce what follows
        # (case, mark, cc) attach forward; everything else (adverbs, obliques) attaches backward.
        blocks: list[list] = []  # [role, units]
        forward: list[Unit] = []
        for u, r in zip(units[first:last + 1], roles[first:last + 1]):
            if r != "-":
                blocks.append([r, forward + [u]])
                forward = []
            elif sent.word(u[1]).base_rel in FORWARD_RELS:
                forward.append(u)
            else:
                blocks[-1][1].extend(forward + [u])
                forward = []
        middle = [u for r in target for role, blk in blocks if role == r for u in blk]
        return units[:first] + middle + units[last + 1:]

    return arrange


# Dependents that stay after a clause-final verb: coordination, loosely attached material, punctuation.
VERB_FINAL_STAY = {"punct", "conj", "cc", "parataxis", "discourse", "vocative", "reparandum", "list", "dislocated",
                   "orphan", "goeswith"}


def verb_final_order(sent: Sentence, h: int, units: list[Unit], cm: dict[int, list[int]]) -> list[Unit]:
    """Verb-final clause (X-O-V): everything after the verb except coordination and punctuation moves before it.

    Result: [material before the verb] + [post-verbal subjects] + [post-verbal X: obliques, adverbials, clausal
    complements, in source order] + [post-verbal O] + [verb complex: aux, negation, copula, verb] + [stayers].
    Prepositions are kept, so this is a verb-final but otherwise English order (Turkish/Hindi-type X-O-V word
    order without the head-final phrase structure; see head_final for that).
    """
    roles = clause_roles(sent, h, units, cm)
    if roles is None:
        return units
    vpos = [i for i, r in enumerate(roles) if r == "V"]
    if not vpos:
        return units
    pivot = vpos[0]
    pre, subj, xs, objs, vblock, stay = [], [], [], [], [], []
    forward: list[Unit] = []  # introducing function words (case, mark, cc) travel with the unit after them
    for i, (u, r) in enumerate(zip(units, roles)):
        if r == "V":
            vblock.append(u)
            continue
        if i < pivot:
            pre.append(u)
            continue
        rel = sent.word(u[1]).base_rel if u[0] == "D" else None  # the head itself (copular predicate) never stays
        if rel in VERB_FINAL_STAY:
            stay.extend(forward + [u])
            forward = []
        elif rel in FORWARD_RELS:
            forward.append(u)
        else:
            {"S": subj, "O": objs}.get(r, xs).extend(forward + [u])
            forward = []
    stay = forward + stay
    return pre + subj + xs + objs + vblock + stay


# ----- head direction ----------------------------------------------------------------------------
def _move_block(units: list[Unit], block: list[Unit], to_front: bool, sent: Sentence) -> list[Unit]:
    rest = [u for u in units if u not in block]
    if to_front:
        return block + rest
    # put the block after the last non-punctuation unit, so trailing commas stay trailing
    k = len(rest)
    while k > 0 and sent.word(rest[k - 1][1]).upos == "PUNCT" and rest[k - 1][0] == "D":
        k -= 1
    return rest[:k] + block + rest[k:]


def adposition_side(side: str) -> Arrange:
    """Put adpositions (``case`` dependents tagged ADP) before ("pre") or after ("post") their phrase."""
    if side not in ("pre", "post"):
        raise ValueError(side)

    def arrange(sent: Sentence, h: int, units: list[Unit], cm: dict[int, list[int]]) -> list[Unit]:
        hpos = units.index(("H", h))
        block = [u for u in units if u[0] == "D" and sent.word(u[1]).base_rel == "case"
                 and sent.word(u[1]).upos == "ADP"]
        if not block:
            return units
        if side == "post" and all(units.index(u) < hpos for u in block):
            return _move_block(units, block, to_front=False, sent=sent)
        if side == "pre" and all(units.index(u) > hpos for u in block):
            return _move_block(units, block, to_front=True, sent=sent)
        return units

    return arrange


def relcl_side(side: str) -> Arrange:
    """Put relative clauses (``acl:relcl``) before ("pre") or after ("post") the noun they modify.

    Prenominal clauses go to the start of the noun phrase, after any adposition, so that
    "in the man who came" becomes "in who came the man".
    """
    if side not in ("pre", "post"):
        raise ValueError(side)

    def arrange(sent: Sentence, h: int, units: list[Unit], cm: dict[int, list[int]]) -> list[Unit]:
        hpos = units.index(("H", h))
        rcs = [u for u in units if u[0] == "D" and sent.word(u[1]).deprel == "acl:relcl"]
        if not rcs:
            return units
        if side == "pre":
            movers = [u for u in rcs if units.index(u) > hpos]
            if not movers:
                return units
            rest = [u for u in units if u not in movers]
            k = 0
            while k < len(rest) and rest[k][0] == "D" and (
                sent.word(rest[k][1]).base_rel in ("case", "punct", "cc", "mark")
            ):
                k += 1
            return rest[:k] + movers + rest[k:]
        movers = [u for u in rcs if units.index(u) < hpos]
        if not movers:
            return units
        return _move_block(units, movers, to_front=False, sent=sent)

    return arrange


def combine(*rules: Arrange) -> Arrange:
    def arrange(sent: Sentence, h: int, units: list[Unit], cm: dict[int, list[int]]) -> list[Unit]:
        for r in rules:
            units = r(sent, h, units, cm)
        return units

    return arrange


# ----- Sentence -> Sentence transforms --------------------------------------------------------
def _tf(rule: Arrange, name: str):
    def transform(sent: Sentence) -> Sentence:
        return linearize(sent, rule)[0]

    transform.__name__ = name
    transform.__doc__ = f"Reorder transform {name!r}."
    return transform


svo = _tf(clause_order("SVO"), "svo")
sov = _tf(clause_order("SOV"), "sov")
vso = _tf(clause_order("VSO"), "vso")
vos = _tf(clause_order("VOS"), "vos")
verb_final = _tf(verb_final_order, "verb_final")
osv = _tf(clause_order("OSV"), "osv")
ovs = _tf(clause_order("OVS"), "ovs")
postpositions = _tf(adposition_side("post"), "postpositions")
prepositions = _tf(adposition_side("pre"), "prepositions")
relcl_pre = _tf(relcl_side("pre"), "relcl_pre")
relcl_post = _tf(relcl_side("post"), "relcl_post")
head_final = _tf(combine(adposition_side("post"), relcl_side("pre")), "head_final")
head_initial = _tf(combine(adposition_side("pre"), relcl_side("post")), "head_initial")
