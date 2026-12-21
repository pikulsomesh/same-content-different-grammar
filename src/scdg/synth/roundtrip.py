"""Round-trip faithfulness: compare a spec extracted back from text with the original.

The extractor (a judge model) reads the generated text and writes the content
it finds as JSON, choosing concepts only from a shuffled menu of Concepticon IDs
(the spec's own plus distractors), so the comparison is language-neutral and
needs no string matching. Persons are compared by count and sex, because
their realized names differ by language.

Scores are in [0, 1]:

* ``entities``  multiset F1 over non-person (type, concept) plus person sex counts
* ``predicates`` multiset F1 over event predicates
* ``roles``     F1 over (predicate, role, filler) where filler is the concept or "person"
* ``time``, ``polarity`` accuracy over events matched by predicate
* ``relations`` F1 over (type, predicate_from, predicate_to)
* ``order``     Kendall tau (rescaled to [0, 1]) between event orders over matched predicates
* ``overall``   weighted mean (weights in ``WEIGHTS``)
"""

from __future__ import annotations

from collections import Counter
from typing import Any

WEIGHTS = {"entities": 1.0, "predicates": 2.0, "roles": 2.0, "time": 1.0,
           "polarity": 0.5, "relations": 1.0, "order": 1.0}
ROLES = ("agent", "theme", "recipient", "instrument", "source", "goal", "location")


def _f1(gold: Counter, pred: Counter) -> float:
    if not gold and not pred:
        return 1.0
    tp = sum((gold & pred).values())
    if tp == 0:
        return 0.0
    p, r = tp / sum(pred.values()), tp / sum(gold.values())
    return 2 * p * r / (p + r)


def _entity_keys(spec: dict[str, Any]) -> Counter:
    c: Counter = Counter()
    for e in spec.get("entities", []):
        if e.get("type") == "person":
            c[("person", e.get("sex", "unspecified"))] += 1
        else:
            c[(e.get("type"), e.get("concept"))] += 1
    return c


def _filler(spec: dict[str, Any], eid: str) -> Any:
    for e in spec.get("entities", []):
        if e.get("id") == eid:
            return "person" if e.get("type") == "person" else e.get("concept")
    return None


def _events(spec: dict[str, Any]) -> list[dict[str, Any]]:
    return [v for v in spec.get("events", []) if isinstance(v, dict) and "predicate" in v]


def _match_events(gold: list[dict], pred: list[dict]) -> list[tuple[dict, dict]]:
    """Greedy one-to-one match by predicate, in order of appearance."""
    used: set[int] = set()
    pairs = []
    for g in gold:
        for j, p in enumerate(pred):
            if j not in used and p.get("predicate") == g["predicate"]:
                used.add(j)
                pairs.append((g, p))
                break
    return pairs


def _kendall(a: list[Any], b: list[Any]) -> float:
    common = [x for x in a if x in b]
    if len(common) < 2:
        return 1.0
    pos = {x: b.index(x) for x in common}
    conc = disc = 0
    for i in range(len(common)):
        for j in range(i + 1, len(common)):
            if pos[common[i]] < pos[common[j]]:
                conc += 1
            else:
                disc += 1
    tau = (conc - disc) / (conc + disc)
    return (tau + 1) / 2


def compare(original: dict[str, Any], extracted: dict[str, Any]) -> dict[str, float]:
    ge, pe = _events(original), _events(extracted)
    scores: dict[str, float] = {}
    scores["entities"] = _f1(_entity_keys(original), _entity_keys(extracted))
    scores["predicates"] = _f1(Counter(v["predicate"] for v in ge), Counter(v["predicate"] for v in pe))

    def role_set(spec, evs):
        return Counter((v["predicate"], r, _filler(spec, v[r])) for v in evs for r in ROLES if r in v)

    scores["roles"] = _f1(role_set(original, ge), role_set(extracted, pe))
    pairs = _match_events(ge, pe)
    if pairs:
        scores["time"] = sum(g.get("time") == p.get("time") for g, p in pairs) / len(pairs)
        scores["polarity"] = sum(g.get("polarity", "affirmative") == p.get("polarity", "affirmative")
                                 for g, p in pairs) / len(pairs)
    else:
        scores["time"] = scores["polarity"] = 0.0 if ge else 1.0

    gpred = {v["id"]: v["predicate"] for v in ge}
    ppred = {v.get("id"): v["predicate"] for v in pe}
    grel = Counter((r["type"], gpred.get(r["from"]), gpred.get(r["to"])) for r in original.get("relations", []))
    prel = Counter((r.get("type"), ppred.get(r.get("from")), ppred.get(r.get("to")))
                   for r in extracted.get("relations", []) if isinstance(r, dict))
    scores["relations"] = _f1(grel, prel)

    gorder = [gpred[i] for i in original.get("discourse", {}).get("event_order", []) if i in gpred]
    porder_ids = extracted.get("event_order") or extracted.get("discourse", {}).get("event_order") or [v.get("id") for v in pe]
    porder = [ppred[i] for i in porder_ids if i in ppred]
    scores["order"] = _kendall(gorder, porder)
    total = sum(WEIGHTS.values())
    scores["overall"] = sum(scores[k] * w for k, w in WEIGHTS.items()) / total
    return {k: round(v, 4) for k, v in scores.items()}
