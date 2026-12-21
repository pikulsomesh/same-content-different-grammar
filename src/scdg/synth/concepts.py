"""Concepticon-based concept pool.

Content specs refer to concepts by Concepticon ID (https://concepticon.clld.org)
instead of bare English words. The pool is the World Loanword Database (WOLD)
meaning list (Haspelmath & Tadmor 2009, Concepticon list ``Haspelmath-2009-1460``)
joined with the Concepticon master table for glosses, definitions and
ontological categories. WOLD records, for each meaning, in how many of its
sample languages a word was found (``REPRESENTATION``); filtering on it keeps
concepts that most languages lexicalize, which is what a content spec needs.

Build the committed pool with::

    python -m scdg.synth build-concept-pool

which downloads two TSV files from a pinned Concepticon data release.
"""

from __future__ import annotations

import csv
import io
import urllib.request
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

CONCEPTICON_VERSION = "v3.5.0"
_RAW = "https://raw.githubusercontent.com/concepticon/concepticon-data/{v}/concepticondata/{path}"
CONCEPTICON_URL = _RAW.format(v=CONCEPTICON_VERSION, path="concepticon.tsv")
WOLD_URL = _RAW.format(v=CONCEPTICON_VERSION, path="conceptlists/Haspelmath-2009-1460.tsv")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_POOL = REPO_ROOT / "data" / "synth" / "concept_pool.tsv"

# WOLD semantic fields (numbered 1-24 in the list) -> names.
WOLD_FIELDS = {
    1: "physical world", 2: "kinship", 3: "animals", 4: "body",
    5: "food and drink", 6: "clothing and grooming", 7: "house",
    8: "agriculture and vegetation", 9: "basic actions and technology",
    10: "motion", 11: "possession", 12: "spatial relations", 13: "quantity",
    14: "time", 15: "sense perception", 16: "emotions and values",
    17: "cognition", 18: "speech and language", 19: "social and political relations",
    20: "warfare and hunting", 21: "law", 22: "religion and belief",
    23: "modern world", 24: "miscellaneous function words",
}

# Concept kinds used by the spec. Derived from WOLD part of speech and the
# Concepticon ontological category.
KIND_THING = "thing"        # nouns: objects, animals, places, substances, people roles
KIND_ACTION = "action"      # verbs: event predicates
KIND_PROPERTY = "property"  # adjectives/adverbs: properties, manner
KINDS = (KIND_THING, KIND_ACTION, KIND_PROPERTY)

POOL_FIELDS = [
    "concepticon_id", "gloss", "kind", "pos", "semantic_field",
    "ontological_category", "representation", "borrowing_score", "definition",
]


@dataclass(frozen=True)
class Concept:
    concepticon_id: int
    gloss: str
    kind: str
    pos: str
    semantic_field: str
    ontological_category: str
    representation: int
    borrowing_score: float
    definition: str

    def label(self) -> str:
        """Short language-neutral label shown to generators: ID, gloss and definition."""
        d = self.definition.strip()
        if len(d) > 160:
            d = d[:157].rstrip() + "..."
        return f"C{self.concepticon_id} {self.gloss} ({d})" if d else f"C{self.concepticon_id} {self.gloss}"


def _kind(pos: str) -> str | None:
    return {"Noun": KIND_THING, "Verb": KIND_ACTION,
            "Adjective": KIND_PROPERTY, "Adverb": KIND_PROPERTY}.get(pos)


def _read_tsv(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def _fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8")


def build_pool(concepticon_tsv: str, wold_tsv: str, min_representation: int = 40) -> list[Concept]:
    """Join WOLD meanings with Concepticon definitions; drop rare and function-word concepts.

    Function words are excluded because grammar, not content, should realize them.
    Fields 22 (religion) and 23 (modern world) are kept: the topic list decides
    what gets sampled, and the pool stays a neutral superset.
    """
    master = {row["ID"]: row for row in _read_tsv(concepticon_tsv)}
    seen: set[int] = set()
    out: list[Concept] = []
    for row in _read_tsv(wold_tsv):
        cid = row.get("CONCEPTICON_ID", "").strip()
        if not cid or cid not in master:
            continue
        kind = _kind(row.get("PART_OF_SPEECH", ""))
        if kind is None:
            continue
        rep = row.get("REPRESENTATION", "").strip()
        rep_i = int(rep) if rep.isdigit() else 0
        if rep_i < min_representation:
            continue
        if int(cid) in seen:
            continue
        seen.add(int(cid))
        m = master[cid]
        field = row.get("SEMANTIC_FIELD", "").strip()
        try:
            bscore = float(row.get("BORROWING_SCORE") or "nan")
        except ValueError:
            bscore = float("nan")
        out.append(Concept(
            concepticon_id=int(cid),
            gloss=m["GLOSS"],
            kind=kind,
            pos=row["PART_OF_SPEECH"],
            semantic_field=WOLD_FIELDS.get(int(field), field) if field.isdigit() else field,
            ontological_category=m.get("ONTOLOGICAL_CATEGORY", ""),
            representation=rep_i,
            borrowing_score=round(bscore, 4),
            definition=" ".join((m.get("DEFINITION") or "").split()),
        ))
    out.sort(key=lambda c: c.concepticon_id)
    return out


def download_and_build(min_representation: int = 40) -> list[Concept]:
    return build_pool(_fetch(CONCEPTICON_URL), _fetch(WOLD_URL), min_representation)


def write_pool(concepts: Iterable[Concept], path: Path = DEFAULT_POOL) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(f"# Concepticon {CONCEPTICON_VERSION}: WOLD list Haspelmath-2009-1460 joined with concepticon.tsv. CC BY 4.0.\n")
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(POOL_FIELDS)
        for c in concepts:
            w.writerow([getattr(c, k) for k in POOL_FIELDS])


class ConceptPool:
    """In-memory concept pool keyed by Concepticon ID."""

    def __init__(self, concepts: Iterable[Concept]):
        self.by_id: dict[int, Concept] = {c.concepticon_id: c for c in concepts}

    @classmethod
    def load(cls, path: Path | str = DEFAULT_POOL) -> ConceptPool:
        with open(path, encoding="utf-8") as f:
            lines = [ln for ln in f if not ln.startswith("#")]
        rows = list(csv.DictReader(lines, delimiter="\t"))
        return cls(
            Concept(
                concepticon_id=int(r["concepticon_id"]), gloss=r["gloss"], kind=r["kind"],
                pos=r["pos"], semantic_field=r["semantic_field"],
                ontological_category=r["ontological_category"],
                representation=int(r["representation"]),
                borrowing_score=float(r["borrowing_score"]), definition=r["definition"],
            )
            for r in rows
        )

    def __len__(self) -> int:
        return len(self.by_id)

    def __contains__(self, cid: object) -> bool:
        return cid in self.by_id

    def get(self, cid: int) -> Concept:
        return self.by_id[cid]

    def of_kind(self, kind: str, fields: Iterable[str] | None = None) -> list[Concept]:
        fs = set(fields) if fields is not None else None
        return sorted(
            (c for c in self.by_id.values() if c.kind == kind and (fs is None or c.semantic_field in fs)),
            key=lambda c: c.concepticon_id,
        )
