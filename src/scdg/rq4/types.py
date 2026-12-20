"""Parsed-sentence types.

The canonical definitions live in ``scdg.counterfactual`` (counterfactual-transforms work). Until that package is
importable, a field-compatible fallback is defined here so RQ4 code and tests run on their own. Contract (agreed
with the counterfactual module): ``Word.id`` is the 1-based current linear position, ``head`` refers to ids
(0 = root), every transform is ``Sentence -> Sentence`` and returns a new object, and ``render`` is the only
linearization step.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable, Iterable

try:  # pragma: no cover - exercised once scdg.counterfactual is merged
    from scdg.counterfactual import Sentence, Word, read_conllu, render  # type: ignore[attr-defined]

    HAVE_COUNTERFACTUAL = True
except ImportError:
    HAVE_COUNTERFACTUAL = False

    @dataclass(frozen=True)
    class Word:  # type: ignore[no-redef]
        id: int
        form: str
        lemma: str = "_"
        upos: str = "X"
        xpos: str = "_"
        feats: dict = field(default_factory=dict)
        head: int = 0
        deprel: str = "dep"
        orig_id: int | None = None
        space_after: bool = True

    @dataclass(frozen=True)
    class Sentence:  # type: ignore[no-redef]
        words: list

        @classmethod
        def from_rows(cls, rows: Iterable[dict]) -> "Sentence":
            words = []
            for r in rows:
                feats = r.get("feats") or {}
                if isinstance(feats, str):
                    feats = {} if feats == "_" else dict(kv.split("=", 1) for kv in feats.split("|"))
                misc = r.get("misc") or ""
                words.append(
                    Word(
                        id=int(r["id"]),
                        form=r["form"],
                        lemma=r.get("lemma", "_"),
                        upos=r.get("upos", "X"),
                        xpos=r.get("xpos", "_"),
                        feats=dict(feats),
                        head=int(r.get("head", 0)),
                        deprel=r.get("deprel", "dep"),
                        orig_id=int(r["id"]),
                        space_after="SpaceAfter=No" not in str(misc),
                    )
                )
            return cls(words)

    def render(sent: "Sentence") -> str:  # type: ignore[no-redef]
        out = []
        for w in sent.words:
            out.append(w.form)
            if w.space_after:
                out.append(" ")
        return "".join(out).strip()


    def read_conllu(path) -> list:  # type: ignore[no-redef]
        """Minimal CoNLL-U reader (multiword-token and empty-node lines are skipped)."""
        sents, rows = [], []
        keys = ("id", "form", "lemma", "upos", "xpos", "feats", "head", "deprel", "deps", "misc")
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.rstrip("\n")
                if not line:
                    if rows:
                        sents.append(Sentence.from_rows(rows))
                        rows = []
                    continue
                if line.startswith("#"):
                    continue
                cols = line.split("\t")
                if "-" in cols[0] or "." in cols[0]:
                    continue
                rows.append(dict(zip(keys, cols)))
        if rows:
            sents.append(Sentence.from_rows(rows))
        return sents


Transform = Callable[[Sentence], Sentence]


def rebuild(words: list, like: Sentence | None = None) -> Sentence:
    """Renumber ``words`` (given in new surface order) to 1..n and remap heads.

    Each word's ``id`` must still be its id *before* the edit; inserted words carry a fresh negative id and a
    ``head`` that refers to pre-edit ids. Heads that point at deleted words are re-attached to the deleted word's
    own head (repeated until a surviving word or the root is reached).
    """
    old_to_new = {w.id: i + 1 for i, w in enumerate(words)}
    new = [replace(w, id=old_to_new[w.id], head=old_to_new.get(w.head, 0)) for w in words]
    # keep any sentence-level fields of the source (e.g. init_cap in scdg.counterfactual)
    return replace(like, words=new) if like is not None else Sentence(new)


def delete_leaves(sent: Sentence, drop: set[int]) -> Sentence:
    """Remove words whose id is in ``drop``; their dependents are re-attached to the dropped word's head."""
    by_id = {w.id: w for w in sent.words}

    def surviving_head(h: int) -> int:
        while h in drop:
            h = by_id[h].head
        return h

    kept = [replace(w, head=surviving_head(w.head)) for w in sent.words if w.id not in drop]
    return rebuild(kept, sent)
