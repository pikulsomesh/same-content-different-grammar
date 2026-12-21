"""Versioned prompt templates.

Every generated record stores ``prompt_id`` (name + version), so a change to any
template is visible in the data. Rules from the brief (section 8d):

* one English-language instruction template that names the target language;
  no English text of the document is ever shown to the generator;
* concepts appear as Concepticon IDs with short definitions, not bare words;
* optional features (politeness, evidentiality, pronoun dropping) are left to
  each language's natural default.
"""

from __future__ import annotations

import json
import random
from typing import Any

from .concepts import ConceptPool
from .languages import Language
from .seeds import Seed
from .spec import iter_concepts, load_schema

SPEC_FILL_ID = "spec_fill/v1"
REALIZE_ID = "realize/v1"
EXTRACT_ID = "roundtrip_extract/v1"
JUDGE_ID = "judge/v1"


def _concept_lines(pool: ConceptPool, ids: list[int]) -> str:
    return "\n".join(f"- {pool.get(c).label()}" for c in ids if c in pool)


# ---------------------------------------------------------------- spec filling
SPEC_FILL_SYSTEM = (
    "You design language-neutral content specifications for a multilingual corpus. "
    "A specification describes meaning only: who, what, where, in what order. It never "
    "contains words of any natural language, word order, inflection or idioms. "
    "Reply with one JSON object and nothing else."
)


def spec_fill_messages(seed: Seed, pool: ConceptPool) -> list[dict[str, str]]:
    schema = json.dumps(load_schema(), separators=(",", ":"))
    rels = ", ".join(seed.relation_types)
    user = f"""Write one content specification as JSON that validates against this JSON Schema:
{schema}

Constraints for this document:
- "id": "{seed.doc_id}", "seed_id": "{seed.seed_id}", "topic": "{seed.topic}", "spec_version": 1
- "genre": "{seed.genre}", "register": "{seed.register}", "length": {{"sentences": {seed.sentences}}}
- exactly {seed.n_events} events; use these relation types where they make sense: {rels}
- setting.time: "{seed.time_of_day}"; discourse.perspective: "{seed.perspective}"
- {seed.n_persons} person entities with name slots NAME_1..NAME_{seed.n_persons}{" (dialogue: events carry speaker, addressee and speech_act)" if seed.genre == "dialogue" else ""}
- Every concept is an integer Concepticon ID chosen ONLY from these menus (the gloss and definition are there to tell you the meaning):

Things (entity "concept", entity "role", setting.place):
{_concept_lines(pool, seed.candidate_places + seed.candidate_things)}

Actions (event "predicate"):
{_concept_lines(pool, seed.candidate_actions)}

Properties (entity "properties", event "manner"):
{_concept_lines(pool, seed.candidate_properties)}

Make the events form a coherent, everyday, culturally neutral situation that could happen
in any country. Every entity must take part in at least one event. Every event_order entry
is an event id, each exactly once. Every "why" question targets an event that has a cause
or purpose relation pointing to it. Do not add fields that are not in the schema.
Return only the JSON object."""
    return [{"role": "system", "content": SPEC_FILL_SYSTEM}, {"role": "user", "content": user}]


# ---------------------------------------------------------------- realization
def render_spec_for_realization(spec: dict[str, Any], pool: ConceptPool) -> str:
    """The spec as JSON plus a glossary of the concepts it uses (IDs + definitions)."""
    ids = sorted({cid for _, cid, _ in iter_concepts(spec)})
    clean = {k: v for k, v in spec.items() if k not in ("seed_id", "topic", "tasks", "spec_version")}
    return (json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
            + "\n\nConcept glossary (Concepticon IDs used above):\n" + _concept_lines(pool, ids))


GENRE_HINTS = {
    "narrative": "a short story",
    "explanation": "a short explanatory text",
    "dialogue": "a short conversation written as a dialogue",
    "description": "a short descriptive text",
    "procedure": "a short text explaining how something is done, step by step",
}
REGISTER_HINTS = {"neutral": "everyday neutral", "informal": "informal, casual", "formal": "formal"}


def realize_messages(spec: dict[str, Any], lang: Language, pool: ConceptPool,
                     names: dict[str, str] | None = None) -> list[dict[str, str]]:
    if names:
        name_rule = "Use these personal names: " + ", ".join(f"{k} = {v}" for k, v in sorted(names.items())) + "."
    else:
        name_rule = (f"Replace each NAME_k slot with a common given name that is typical for {lang.name} "
                     "speakers, matching the person's sex, and keep it the same throughout.")
    system = (f"You are a skilled native writer of {lang.name}. You write original texts directly in "
              f"{lang.name}, the way a fluent native speaker would compose them; you never translate.")
    user = f"""Write {GENRE_HINTS[spec['genre']]} in {lang.name}, about {spec['length']['sentences']} sentences long,
that expresses exactly the content below. Register: {REGISTER_HINTS[spec['register']]}.

Rules:
- Express every entity, event, relation and the time of each event; add no new events or characters.
- Tell the events in the order given by discourse.event_order.
- The specification is language-neutral. Choose words, word order, tense and aspect, politeness,
  evidentiality and whether to drop pronouns the way {lang.name} naturally does.
- Use the standard writing system for {lang.name}. Do not mix in other languages.
- {name_rule}
- Do not mention identifiers (E1, V2, C123), the specification or these instructions.
- Output only the text: no title, no notes, no quotation marks around it.

Content specification:
{render_spec_for_realization(spec, pool)}"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ---------------------------------------------------------------- round trip
def extraction_menu(spec: dict[str, Any], pool: ConceptPool, n_distractors: int = 8,
                    seed: int = 0) -> list[int]:
    """Concepts the extractor may choose from: the spec's own plus same-kind distractors, shuffled."""
    rng = random.Random(f"menu:{spec['id']}:{seed}")
    own = sorted({cid for _, cid, _ in iter_concepts(spec)})
    kinds = {pool.get(c).kind for c in own if c in pool}
    others = [c.concepticon_id for k in sorted(kinds) for c in pool.of_kind(k) if c.concepticon_id not in own]
    menu = own + rng.sample(others, min(n_distractors, len(others)))
    rng.shuffle(menu)
    return menu


def extract_messages(text: str, lang: Language, spec: dict[str, Any], pool: ConceptPool) -> list[dict[str, str]]:
    menu = extraction_menu(spec, pool)
    user = f"""Read this {lang.name} text and extract its content as JSON.

Text:
<<<
{text}
>>>

Return one JSON object with these keys:
- "entities": list of {{"id": "E1"..., "type": one of person|group|animal|object|substance|place,
  "concept": Concepticon ID from the menu or null for named persons, "sex": female|male|unspecified (persons),
  "count": integer if stated}}
- "events": list of {{"id": "V1"..., "predicate": Concepticon ID from the menu, "agent"/"theme"/"recipient"/
  "instrument"/"source"/"goal"/"location": entity ids where present, "time": past|present|future,
  "polarity": affirmative|negative}}
- "relations": list of {{"type": cause|purpose|contrast|condition|concession|sequence|simultaneous,
  "from": event id, "to": event id}}
- "event_order": event ids in the order the text tells them.
Only use concepts from this menu; if a meaning is not in the menu, leave it out.
{_concept_lines(pool, menu)}
Return only the JSON object."""
    return [{"role": "system", "content": "You are a careful annotator. Reply with JSON only."},
            {"role": "user", "content": user}]


# ---------------------------------------------------------------- judging
JUDGE_RUBRIC = """Score the text on three 1-5 scales and flag problems.
fluency: 5 = reads like careful native writing; 3 = understandable with clear errors; 1 = broken.
faithfulness: 5 = every entity, event, relation and time in the specification is expressed and nothing
  is added; 3 = one or two items missing or wrong; 1 = mostly unrelated.
naturalness: 5 = phrasing a native writer would choose; 3 = noticeably translated-sounding or calqued;
  1 = word-for-word English structure.
Flags (true/false): wrong_language, mixed_script, mentions_identifiers, added_content, truncated.
Reply with JSON only: {"fluency": int, "faithfulness": int, "naturalness": int, "flags": {...},
"missing": [ids], "added": [short notes], "comment": "one sentence in English"}"""


def judge_messages(text: str, lang: Language, spec: dict[str, Any], pool: ConceptPool) -> list[dict[str, str]]:
    user = f"""You are judging a text that should be written in {lang.name} and should express the
content specification below.

{JUDGE_RUBRIC}

Content specification:
{render_spec_for_realization(spec, pool)}

Text:
<<<
{text}
>>>"""
    return [{"role": "user", "content": user}]
