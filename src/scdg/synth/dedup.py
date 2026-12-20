"""Near-duplicate removal for content specs.

The brief (section 8c) suggests embedding similarity. Specs here are almost
entirely Concepticon IDs and role labels, so a language-neutral set similarity
over their content features is more direct, needs no embedding model, and cannot
leak English: two specs are near-duplicates when the Jaccard similarity of their
feature sets is at least ``threshold``. MinHash with locality-sensitive hashing
(LSH) keeps this near-linear for ~50,000 specs; candidate pairs are then checked
with exact Jaccard.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

_MASK = (1 << 61) - 1


def features(spec: dict[str, Any]) -> set[str]:
    ents = {e["id"]: e for e in spec.get("entities", [])}

    def filler(eid: str) -> str:
        e = ents.get(eid, {})
        return str(e.get("concept", e.get("role", e.get("type", "?"))))

    f = {f"genre:{spec.get('genre')}"}
    for e in ents.values():
        if "concept" in e:
            f.add(f"c:{e['concept']}")
        for p in e.get("properties", []):
            f.add(f"p:{p}")
    preds = {v["id"]: v["predicate"] for v in spec.get("events", [])}
    for v in spec.get("events", []):
        f.add(f"v:{v['predicate']}")
        for role in ("agent", "theme", "recipient", "instrument", "source", "goal", "location"):
            if role in v:
                f.add(f"r:{v['predicate']}:{role}:{filler(v[role])}")
    for r in spec.get("relations", []):
        f.add(f"rel:{r['type']}:{preds.get(r['from'])}:{preds.get(r['to'])}")
    return f


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def _hash(x: str, i: int) -> int:
    return int.from_bytes(hashlib.blake2b(x.encode(), digest_size=8, salt=i.to_bytes(8, "little")).digest(), "little") & _MASK


def minhash(feats: Iterable[str], num_perm: int = 64) -> tuple[int, ...]:
    fs = list(feats) or ["<empty>"]
    return tuple(min(_hash(x, i) for x in fs) for i in range(num_perm))


def near_duplicates(specs: list[dict[str, Any]], threshold: float = 0.8,
                    num_perm: int = 64, bands: int = 16) -> list[tuple[str, str, float]]:
    """Return (kept_id, duplicate_id, jaccard) pairs, keeping the earlier spec."""
    rows = num_perm // bands
    feats = [features(s) for s in specs]
    sigs = [minhash(f, num_perm) for f in feats]
    buckets: dict[tuple[int, tuple[int, ...]], list[int]] = defaultdict(list)
    for idx, sig in enumerate(sigs):
        for b in range(bands):
            buckets[(b, sig[b * rows:(b + 1) * rows])].append(idx)
    cand: set[tuple[int, int]] = set()
    for members in buckets.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                cand.add((members[i], members[j]))
    out = []
    for i, j in sorted(cand):
        s = jaccard(feats[i], feats[j])
        if s >= threshold:
            out.append((specs[i]["id"], specs[j]["id"], round(s, 4)))
    return out


def deduplicate(specs: list[dict[str, Any]], threshold: float = 0.8) -> tuple[list[dict[str, Any]], list[tuple[str, str, float]]]:
    """Greedy in input order: a spec is dropped if a still-kept earlier spec is its near-duplicate."""
    pos = {s["id"]: k for k, s in enumerate(specs)}
    pairs = sorted(near_duplicates(specs, threshold), key=lambda p: (pos[p[0]], pos[p[1]]))
    drop: set[str] = set()
    used = []
    for a, b, s in pairs:
        if a in drop or b in drop:
            continue
        drop.add(b)
        used.append((a, b, s))
    return [s for s in specs if s["id"] not in drop], used
