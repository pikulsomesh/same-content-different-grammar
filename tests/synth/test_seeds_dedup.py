import copy

from scdg.synth.dedup import deduplicate, features, jaccard
from scdg.synth.seeds import sample_seed, sample_seeds, skeleton_spec
from scdg.synth.spec import validate_spec


def test_seeds_deterministic_and_prefix_stable(pool):
    a = sample_seeds(pool, 20)
    b = sample_seeds(pool, 40)
    assert [s.to_dict() for s in a] == [s.to_dict() for s in b[:20]]
    assert sample_seed(pool, 7).to_dict() == b[7].to_dict()
    assert sample_seed(pool, 7, base_seed=1).to_dict() != b[7].to_dict()


def test_seed_menus_have_right_kinds(pool):
    for s in sample_seeds(pool, 200):
        assert len(s.candidate_actions) >= s.n_events
        assert all(pool.get(c).kind == "action" for c in s.candidate_actions)
        assert all(pool.get(c).kind == "thing" for c in s.candidate_things + s.candidate_places)
        assert all(pool.get(c).kind == "property" for c in s.candidate_properties)
        ids = s.candidate_actions + s.candidate_things + s.candidate_places + s.candidate_properties
        assert len(ids) == len(set(ids))
        if s.genre == "dialogue":
            assert s.n_persons >= 2


def test_skeleton_specs_validate(pool):
    for s in sample_seeds(pool, 500):
        assert validate_spec(skeleton_spec(s), pool) == [], s.seed_id


def test_dedup(example_spec):
    a = example_spec
    b = copy.deepcopy(a)
    b["id"] = "doc_000002"
    c = copy.deepcopy(a)
    c["id"] = "doc_000003"
    for v in c["events"]:
        v["predicate"] += 1
    for e in c["entities"]:
        if "concept" in e:
            e["concept"] += 1
    assert jaccard(features(a), features(b)) == 1.0
    kept, pairs = deduplicate([a, b, c], threshold=0.8)
    assert [s["id"] for s in kept] == ["doc_004217", "doc_000003"]
    assert pairs[0][:2] == ("doc_004217", "doc_000002")


def test_fixed_names_are_deterministic_distinct_and_length_matched(tmp_path, example_spec):
    from scdg.synth import names

    rows = [{"name": n, "sex": "female", "count": 10 - i} for i, n in enumerate(["Ana", "Maria", "Lucia", "Bea", "Xiomarita"])]
    rows += [{"name": n, "sex": "male", "count": 10 - i} for i, n in enumerate(["Juan", "Pedro", "Luis", "Bartolomeo", "Jo"])]
    names.write_list("tst", rows, root=tmp_path)
    names.load_list.cache_clear()
    m1 = names.assign(example_spec, "tst", root=tmp_path)
    m2 = names.assign(example_spec, "tst", root=tmp_path)
    assert m1 == m2 and set(m1) == {"NAME_1", "NAME_2"} and len(set(m1.values())) == 2
    lists = names.load_list("tst", root=tmp_path)
    assert "Xiomarita" not in lists["female"] and "Bartolomeo" not in lists["male"]
    assert names.assign(example_spec, "nope", root=tmp_path) is None
