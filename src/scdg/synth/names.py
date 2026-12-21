"""Fixed per-language name lists for the NAME_k slots in content specs.

Decision (Dec 20, 2026): names come from fixed per-language lists, not from the
generator, so the corpus is reproducible and the slot -> name mapping is
recorded with every document. Lists live in ``data/synth/names/<lang>.tsv``
(columns ``name``, ``sex``, ``count``), built from Wikidata by
``python scripts/synth.py build-name-lists`` (needs access to query.wikidata.org).

Length matching: only names whose length (in Unicode characters) lies in the
middle half of the language's list are used, so no language gets systematically
long or short names. Assignment is a pure function of (spec id, language, slot).
"""

from __future__ import annotations

import csv
import hashlib
import json
import statistics
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

from .concepts import REPO_ROOT

NAMES_DIR = REPO_ROOT / "data" / "synth" / "names"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"

# Given names (female Q11879590, male Q12308941) of people who speak, write or sign
# the language (P1412), labelled in the language's Wikimedia code (P424), by frequency.
QUERY = """
SELECT ?label ?sex (COUNT(DISTINCT ?p) AS ?n) WHERE {{
  ?L wdt:P220 "{iso}" ; wdt:P424 ?wm .
  ?p wdt:P31 wd:Q5 ; wdt:P1412 ?L ; wdt:P735 ?name .
  VALUES (?type ?sex) {{ (wd:Q11879590 "female") (wd:Q12308941 "male") }}
  ?name wdt:P31 ?type ; rdfs:label ?label .
  FILTER(LANG(?label) = ?wm)
}} GROUP BY ?label ?sex ORDER BY DESC(?n) LIMIT {limit}
"""


def fetch_wikidata(iso: str, limit: int = 600, user_agent: str = "scdg-research/0.1") -> list[dict[str, Any]]:
    url = WIKIDATA_SPARQL + "?" + urllib.parse.urlencode({"query": QUERY.format(iso=iso, limit=limit),
                                                          "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310
        data = json.loads(r.read().decode())
    out = []
    for b in data["results"]["bindings"]:
        name = b["label"]["value"].strip()
        if name and " " not in name:
            out.append({"name": name, "sex": b["sex"]["value"], "count": int(b["n"]["value"])})
    return out


def write_list(lang: str, rows: list[dict[str, Any]], top_per_sex: int = 100, root: Path = NAMES_DIR) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    keep = []
    for sex in ("female", "male"):
        keep += sorted((r for r in rows if r["sex"] == sex), key=lambda r: -r["count"])[:top_per_sex]
    p = root / f"{lang}.tsv"
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "sex", "count"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(keep)
    return p


@lru_cache(maxsize=64)
def load_list(lang: str, root: Path = NAMES_DIR) -> dict[str, tuple[str, ...]] | None:
    """sex -> length-matched names, most frequent first; None if no list exists."""
    p = root / f"{lang}.tsv"
    if not p.exists():
        return None
    with open(p, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    out = {}
    for sex in ("female", "male"):
        names = [r["name"] for r in rows if r["sex"] == sex]
        if len(names) >= 4:
            q1, _, q3 = statistics.quantiles([len(n) for n in names], n=4)
            names = [n for n in names if q1 <= len(n) <= q3]
        out[sex] = tuple(names)
    return out


def assign(spec: dict[str, Any], lang: str, root: Path = NAMES_DIR) -> dict[str, str] | None:
    """Map each NAME_k slot in the spec to a distinct name from the language's list."""
    lists = load_list(lang, root)
    if lists is None:
        return None
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for e in spec.get("entities", []):
        slot = e.get("name")
        if not slot:
            continue
        sex = e.get("sex") if e.get("sex") in ("female", "male") else "female"
        cands = [n for n in lists.get(sex, ()) if n not in used] or [n for n in lists.get("female", ()) + lists.get("male", ()) if n not in used]
        if not cands:
            return None
        h = int(hashlib.sha256(f"{spec['id']}|{lang}|{slot}".encode()).hexdigest(), 16)
        mapping[slot] = cands[h % len(cands)]
        used.add(mapping[slot])
    return mapping
