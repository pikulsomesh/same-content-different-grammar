"""Content-spec validation: JSON Schema plus cross-reference and concept checks.

``validate_spec(spec, pool)`` returns a list of human-readable problems; an empty
list means the spec is valid. The schema enforces shape; this module enforces
what a schema cannot: unique IDs, references that resolve, an event order that is
a permutation of the events, concept IDs that exist in the pool and have the
right kind (predicates are actions, entities are things, properties and manner
are properties), and genre-specific rules.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .concepts import KIND_ACTION, KIND_PROPERTY, KIND_THING, ConceptPool

SCHEMA_PATH = Path(__file__).with_name("schema") / "content_spec.schema.json"
ROLE_FIELDS = ("agent", "theme", "recipient", "instrument", "source", "goal", "location", "speaker", "addressee")


@lru_cache(maxsize=1)
def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    schema = load_schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def schema_errors(spec: Any) -> list[str]:
    errs = sorted(_validator().iter_errors(spec), key=lambda e: list(e.absolute_path))
    return [f"schema: {'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in errs]


def semantic_errors(spec: dict[str, Any], pool: ConceptPool | None = None) -> list[str]:
    out: list[str] = []
    ents = spec.get("entities", [])
    evs = spec.get("events", [])
    ent_ids = [e["id"] for e in ents]
    ev_ids = [v["id"] for v in evs]
    for kind, ids in (("entity", ent_ids), ("event", ev_ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            out.append(f"duplicate {kind} ids: {dup}")
    E, V = set(ent_ids), set(ev_ids)
    by_id = {e["id"]: e for e in ents}

    # entity references
    for e in ents:
        for f in ("part_of", "possessor"):
            if f in e and e[f] not in E:
                out.append(f"{e['id']}.{f} -> unknown entity {e[f]}")
            if e.get(f) == e["id"]:
                out.append(f"{e['id']}.{f} refers to itself")
    names = [e["name"] for e in ents if "name" in e]
    if len(names) != len(set(names)):
        out.append(f"name slots reused: {names}")
    if names:
        nums = sorted(int(n.split("_")[1]) for n in names)
        if nums != list(range(1, len(nums) + 1)):
            out.append(f"name slots must be NAME_1..NAME_{len(nums)} in any order, got {sorted(names)}")

    # events
    used: set[str] = set()
    for v in evs:
        for f in ROLE_FIELDS:
            if f in v:
                if v[f] not in E:
                    out.append(f"{v['id']}.{f} -> unknown entity {v[f]}")
                else:
                    used.add(v[f])
        if "agent" not in v and "theme" not in v and "speaker" not in v:
            out.append(f"{v['id']} has no participant (agent, theme or speaker)")
        if "agent" in v and v.get("agent") == v.get("theme") and v["agent"] in by_id:
            # reflexives are fine, but flag accidental copies of a non-person
            if by_id[v["agent"]].get("type") not in ("person", "group", "animal"):
                out.append(f"{v['id']}: agent and theme are the same non-animate entity")
        if "location" in v and v["location"] in by_id and by_id[v["location"]]["type"] not in ("place", "object"):
            out.append(f"{v['id']}.location should be a place or object entity")
    for e in ents:
        refs = {e.get("part_of"), e.get("possessor")} | {x.get("part_of") for x in ents} | {x.get("possessor") for x in ents}
        if e["id"] not in used and e["id"] not in refs and e["id"] != spec.get("discourse", {}).get("narrator"):
            out.append(f"entity {e['id']} is never used by an event")

    for r in spec.get("relations", []):
        for f in ("from", "to"):
            if r[f] not in V:
                out.append(f"relation {r['type']} {f} -> unknown event {r[f]}")
        if r["from"] == r["to"]:
            out.append(f"relation {r['type']} links {r['from']} to itself")

    d = spec.get("discourse", {})
    order = d.get("event_order", [])
    if sorted(order) != sorted(ev_ids):
        out.append(f"discourse.event_order {order} is not a permutation of events {ev_ids}")
    if d.get("perspective") == "first_person":
        n = d.get("narrator")
        if n is None:
            out.append("first_person perspective needs discourse.narrator")
        elif n not in E or by_id[n]["type"] != "person":
            out.append("discourse.narrator must be a person entity")
    elif "narrator" in d and d["narrator"] not in E:
        out.append("discourse.narrator -> unknown entity")

    for q in spec.get("tasks", {}).get("questions", []):
        if q["target"] not in E | V:
            out.append(f"question {q['type']} -> unknown target {q['target']}")
        if q["type"] == "why" and q["target"] in V:
            if not any(r["to"] == q["target"] and r["type"] in ("cause", "purpose") for r in spec.get("relations", [])):
                out.append(f"'why {q['target']}' has no cause/purpose relation into it")

    genre = spec.get("genre")
    persons = [e for e in ents if e["type"] == "person"]
    if genre == "dialogue":
        if len(persons) < 2:
            out.append("dialogue needs at least two person entities")
        if not any("speaker" in v for v in evs):
            out.append("dialogue needs events with a speaker")
    elif any("speaker" in v for v in evs) and genre not in ("narrative",):
        out.append(f"speaker is only allowed in dialogue or narrative, not {genre}")

    n_ev = len(evs)
    sent = spec.get("length", {}).get("sentences", 0)
    if sent and sent < n_ev:
        out.append(f"length.sentences={sent} is fewer than the {n_ev} events")

    if pool is not None:
        out.extend(concept_errors(spec, pool))
    return out


def iter_concepts(spec: dict[str, Any]):
    """Yield (path, concept_id, expected_kind) for every concept reference."""
    place = spec.get("setting", {}).get("place")
    if place is not None:
        yield "setting.place", place, KIND_THING
    for e in spec.get("entities", []):
        if "concept" in e:
            yield f"{e['id']}.concept", e["concept"], KIND_THING
        if "role" in e:
            yield f"{e['id']}.role", e["role"], KIND_THING
        for i, p in enumerate(e.get("properties", [])):
            yield f"{e['id']}.properties[{i}]", p, KIND_PROPERTY
    for v in spec.get("events", []):
        yield f"{v['id']}.predicate", v["predicate"], KIND_ACTION
        if "manner" in v:
            yield f"{v['id']}.manner", v["manner"], KIND_PROPERTY
    for i, c in enumerate(spec.get("discourse", {}).get("point", [])):
        yield f"discourse.point[{i}]", c, None


def concept_errors(spec: dict[str, Any], pool: ConceptPool) -> list[str]:
    out = []
    for path, cid, kind in iter_concepts(spec):
        if cid not in pool:
            out.append(f"{path}: concept C{cid} is not in the concept pool")
        elif kind is not None and pool.get(cid).kind != kind:
            out.append(f"{path}: C{cid} {pool.get(cid).gloss} is a {pool.get(cid).kind}, expected {kind}")
    return out


def validate_spec(spec: Any, pool: ConceptPool | None = None) -> list[str]:
    errs = schema_errors(spec)
    if errs:
        return errs  # cross-reference checks assume the schema shape
    return semantic_errors(spec, pool)


def extract_json(text: str) -> Any:
    """Parse the first JSON object in a model reply (tolerates code fences and prose)."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rsplit("```", 1)[0]
    start = t.find("{")
    if start < 0:
        raise ValueError("no JSON object in reply")
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(t[start:])
    return obj
