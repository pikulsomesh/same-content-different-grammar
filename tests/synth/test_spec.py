import copy

import pytest

from scdg.synth.concepts import KIND_ACTION, KIND_PROPERTY, KIND_THING
from scdg.synth.spec import extract_json, validate_spec


def test_pool_shape(pool):
    assert len(pool) > 900
    kinds = {c.kind for c in pool.by_id.values()}
    assert kinds == {KIND_THING, KIND_ACTION, KIND_PROPERTY}
    assert pool.get(1571).gloss == "SELL"
    assert pool.get(1571).label().startswith("C1571 SELL (")


def test_example_spec_is_valid(example_spec, pool):
    assert validate_spec(example_spec, pool) == []


@pytest.mark.parametrize("mutate,needle", [
    (lambda s: s["events"][0].update(agent="E9"), "unknown entity E9"),
    (lambda s: s["discourse"].update(event_order=["V1", "V2"]), "not a permutation"),
    (lambda s: s["relations"].append({"type": "cause", "from": "V1", "to": "V7"}), "unknown event V7"),
    (lambda s: s["events"][0].update(predicate=1507), "expected action"),
    (lambda s: s["entities"][2].update(concept=999999), "not in the concept pool"),
    (lambda s: s["entities"][1].update(name="NAME_1"), "name slots reused"),
    (lambda s: s["entities"].append({"id": "E5", "type": "animal", "concept": 1507}), "never used"),
    (lambda s: s.update(relations=[]), "'why V3' has no cause"),
    (lambda s: s.update(genre="dialogue"), "dialogue needs events with a speaker"),
    (lambda s: s["length"].update(sentences=3) or s["events"].append(
        {"id": "V4", "predicate": 1869, "agent": "E2", "time": "future"}) or s["discourse"]["event_order"].append("V4"),
     "fewer than the 4 events"),
    (lambda s: s["discourse"].update(perspective="first_person"), "needs discourse.narrator"),
])
def test_semantic_errors(example_spec, pool, mutate, needle):
    s = copy.deepcopy(example_spec)
    mutate(s)
    errs = validate_spec(s, pool)
    assert any(needle in e for e in errs), errs


@pytest.mark.parametrize("mutate", [
    lambda s: s.update(genre="poem"),
    lambda s: s.update(extra=1),
    lambda s: s["entities"][2].pop("concept"),           # non-person needs a concept
    lambda s: s["entities"][2].update(name="NAME_3"),     # only persons have names
    lambda s: s["entities"][0].pop("sex"),               # persons need sex
    lambda s: s["events"][0].update(time="yesterday"),
    lambda s: s["events"][0].update(predicate="sell"),   # concepts are IDs, never English words
    lambda s: s.update(id="doc_1"),
])
def test_schema_errors(example_spec, pool, mutate):
    s = copy.deepcopy(example_spec)
    mutate(s)
    errs = validate_spec(s, pool)
    assert errs and errs[0].startswith("schema:"), errs


def test_extract_json_tolerates_fences_and_prose():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Here it is: {"a": {"b": 2}} trailing') == {"a": {"b": 2}}
    with pytest.raises(ValueError):
        extract_json("no json")
