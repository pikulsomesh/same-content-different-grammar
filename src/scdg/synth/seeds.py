"""Deterministic seed sampler: topic x genre x event template x Concepticon concepts.

A seed is the input to spec filling. It fixes the topic, genre, register, number
of events, which discourse relations to use, the target length, and a menu of
candidate concepts (by Concepticon ID) the spec filler must choose from. Seeds
are a pure function of ``(base_seed, index)``, so any seed can be regenerated
without the others, and adding seeds never changes earlier ones.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import asdict, dataclass, field
from typing import Any

from .concepts import KIND_ACTION, KIND_PROPERTY, KIND_THING, ConceptPool

# topic -> WOLD semantic fields its concepts are drawn from (primary first).
TOPICS: dict[str, tuple[str, ...]] = {
    "market_trade": ("possession", "food and drink", "agriculture and vegetation", "quantity"),
    "farming": ("agriculture and vegetation", "animals", "physical world", "time"),
    "family_life": ("kinship", "house", "food and drink", "emotions and values"),
    "travel": ("motion", "physical world", "spatial relations", "time"),
    "weather_seasons": ("physical world", "time", "sense perception"),
    "animals": ("animals", "physical world", "motion", "body"),
    "health_body": ("body", "sense perception", "emotions and values"),
    "cooking_food": ("food and drink", "basic actions and technology", "house"),
    "building_crafts": ("basic actions and technology", "house", "physical world"),
    "learning_teaching": ("cognition", "speech and language", "social and political relations"),
    "community_disputes": ("social and political relations", "law", "speech and language"),
    "celebration": ("social and political relations", "food and drink", "clothing and grooming", "emotions and values"),
    "fishing_hunting": ("warfare and hunting", "animals", "physical world", "motion"),
    "clothing_weaving": ("clothing and grooming", "basic actions and technology", "possession"),
    "friendship_feelings": ("emotions and values", "social and political relations", "speech and language"),
}

GENRES = {"narrative": 0.40, "explanation": 0.20, "dialogue": 0.20, "description": 0.10, "procedure": 0.10}
REGISTERS = {"neutral": 0.70, "informal": 0.20, "formal": 0.10}
RELATIONS = ("cause", "purpose", "contrast", "condition", "concession", "sequence", "simultaneous")
TIMES = ("morning", "afternoon", "evening", "night", "unspecified")
# Fields any topic may also borrow from, so every topic has enough actions.
GENERAL_FIELDS = ("basic actions and technology", "motion", "possession", "sense perception", "spatial relations")


@dataclass
class Seed:
    seed_id: str
    doc_id: str
    topic: str
    genre: str
    register: str
    n_events: int
    sentences: int
    relation_types: list[str]
    time_of_day: str
    perspective: str
    n_persons: int
    candidate_things: list[int] = field(default_factory=list)
    candidate_actions: list[int] = field(default_factory=list)
    candidate_properties: list[int] = field(default_factory=list)
    candidate_places: list[int] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _rng(base_seed: int, index: int) -> random.Random:
    h = hashlib.sha256(f"scdg-seed:{base_seed}:{index}".encode()).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


def _weighted(rng: random.Random, table: dict[str, float]) -> str:
    keys = sorted(table)
    return rng.choices(keys, weights=[table[k] for k in keys], k=1)[0]


def _pick(rng: random.Random, items: list[int], k: int, exclude: set[int]) -> list[int]:
    cand = [c for c in items if c not in exclude]
    k = min(k, len(cand))
    out = rng.sample(cand, k)
    exclude.update(out)
    return sorted(out)


def sample_seed(pool: ConceptPool, index: int, base_seed: int = 20261220, max_sentences: int = 20) -> Seed:
    """``max_sentences`` only clips the target length (it draws nothing), so the default reproduces
    the bake-off seeds exactly; the Phase 2 corpus uses 12 to keep units near Bible-verse scale."""
    rng = _rng(base_seed, index)
    topic = sorted(TOPICS)[rng.randrange(len(TOPICS))]
    fields = TOPICS[topic]
    genre = _weighted(rng, GENRES)
    register = _weighted(rng, REGISTERS)
    n_events = rng.randint(2, 6)
    n_rel = rng.randint(1, max(1, n_events - 1))
    rel_types = sorted(rng.sample(RELATIONS, n_rel))
    sentences = max(6, min(max_sentences, 3 * n_events + rng.randint(-1, 2)))
    n_persons = 2 if genre == "dialogue" else rng.choice((1, 1, 2, 2, 3))
    perspective = "first_person" if genre == "narrative" and rng.random() < 0.2 else "third_person"

    seen: set[int] = set()
    things_topic = pool.of_kind(KIND_THING, fields)
    places = [c.concepticon_id for c in things_topic + pool.of_kind(KIND_THING, ("physical world", "house", "spatial relations"))
              if c.ontological_category == "Person/Thing"]
    cand_places = _pick(rng, sorted(set(places)), 3, seen)
    cand_things = _pick(rng, [c.concepticon_id for c in things_topic], 8, seen)
    cand_things += _pick(rng, [c.concepticon_id for c in pool.of_kind(KIND_THING)], 2, seen)
    acts_topic = [c.concepticon_id for c in pool.of_kind(KIND_ACTION, fields)]
    acts_gen = [c.concepticon_id for c in pool.of_kind(KIND_ACTION, GENERAL_FIELDS)]
    cand_actions = _pick(rng, acts_topic, n_events + 2, seen)
    cand_actions += _pick(rng, acts_gen, max(2, 2 * n_events - len(cand_actions)), seen)
    cand_props = _pick(rng, [c.concepticon_id for c in pool.of_kind(KIND_PROPERTY)], 4, seen)

    return Seed(
        seed_id=f"seed_{index:06d}", doc_id=f"doc_{index:06d}", topic=topic, genre=genre,
        register=register, n_events=n_events, sentences=sentences, relation_types=rel_types,
        time_of_day=rng.choice(TIMES), perspective=perspective, n_persons=n_persons,
        candidate_things=sorted(cand_things), candidate_actions=sorted(cand_actions),
        candidate_properties=cand_props, candidate_places=cand_places,
    )


def sample_seeds(pool: ConceptPool, n: int, start: int = 0, base_seed: int = 20261220,
                 max_sentences: int = 20) -> list[Seed]:
    return [sample_seed(pool, i, base_seed, max_sentences) for i in range(start, start + n)]


def skeleton_spec(seed: Seed) -> dict[str, Any]:
    """A valid but content-poor spec built from a seed without any model.

    Used by the mock provider, tests and dry runs. Real specs come from the
    spec-filling model, which picks coherent predicates and arguments.
    """
    rng = _rng(0, int(seed.seed_id.split("_")[1]))
    ents: list[dict[str, Any]] = []
    for i in range(seed.n_persons):
        ents.append({"id": f"E{i + 1}", "type": "person", "sex": rng.choice(["female", "male"]), "name": f"NAME_{i + 1}"})
    obj_id = f"E{len(ents) + 1}"
    ents.append({"id": obj_id, "type": "object", "concept": seed.candidate_things[0], "count": rng.randint(1, 5)})
    place_id = f"E{len(ents) + 1}"
    ents.append({"id": place_id, "type": "place", "concept": seed.candidate_places[0]})
    events = []
    for j in range(seed.n_events):
        v: dict[str, Any] = {
            "id": f"V{j + 1}", "predicate": seed.candidate_actions[j % len(seed.candidate_actions)],
            "agent": f"E{(j % seed.n_persons) + 1}", "theme": obj_id, "time": "past",
        }
        if seed.n_persons > 1:
            v["recipient"] = f"E{((j + 1) % seed.n_persons) + 1}"
        if j == 0:
            v["location"] = place_id
        if seed.genre == "dialogue":
            v["speaker"] = f"E{(j % 2) + 1}"
            v["addressee"] = f"E{((j + 1) % 2) + 1}"
            v["speech_act"] = "statement"
        events.append(v)
    ids = [v["id"] for v in events]
    rels = []
    for k, t in enumerate(seed.relation_types):
        if k + 1 < len(ids):
            rels.append({"type": t, "from": ids[k], "to": ids[k + 1]})
    spec = {
        "id": seed.doc_id, "spec_version": 1, "seed_id": seed.seed_id, "topic": seed.topic,
        "genre": seed.genre, "register": seed.register, "length": {"sentences": seed.sentences},
        "setting": {"place": seed.candidate_places[0], "time": seed.time_of_day},
        "entities": ents, "events": events, "relations": rels,
        "discourse": {"event_order": ids, "perspective": seed.perspective},
        "tasks": {"summary_sentences": 2, "questions": [{"type": "what", "target": obj_id}]},
    }
    if seed.perspective == "first_person":
        spec["discourse"]["narrator"] = "E1"
    return spec
