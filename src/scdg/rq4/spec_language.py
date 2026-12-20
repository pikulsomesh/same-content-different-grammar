"""The content-spec "51st language" (RQ4, exploratory).

A model is trained on serialized, language-neutral content descriptions instead of natural text. Two sources:

* **Synthetic arm** (only if the decision gate calls for generation): the JSON content specs of brief section 8c.
  ``serialize_spec`` turns each spec into one training document.
* **Bible arm fallback** (always available): there are no specs for Bible verses, so ``frames_from_sentence``
  derives a predicate-argument frame per clause from the English dependency parse (lemmas, roles, tense,
  negation). This is a *parse-derived* representation and English-lexicalized; the paper must say so.

Two text formats, so the result does not hinge on JSON punctuation:

* ``json``: canonical minified JSON (sorted keys, no spaces).
* ``compact``: an S-expression-like form with the same content and about half the bytes.

Specs carry less surface detail than text, so raw surprisal is *not* compared with natural languages; see
``counterfactual/RQ4.md`` for the task-based comparison.
"""
from __future__ import annotations

import json
from typing import Any, Iterable

from .types import Sentence

# Fields that describe the task set or bookkeeping, not the document's content. Never part of training text.
NON_CONTENT_KEYS = ("id", "tasks")


def content_only(spec: dict) -> dict:
    return {k: v for k, v in spec.items() if k not in NON_CONTENT_KEYS}


def _atom(v: Any) -> str:
    s = str(v)
    if s == "" or any(c in s for c in " ()=\n\t\""):
        return json.dumps(s, ensure_ascii=False)
    return s


def _kv(d: dict, skip: Iterable[str] = ()) -> list[str]:
    out = []
    for k in sorted(d):
        if k in skip:
            continue
        v = d[k]
        if isinstance(v, dict):
            out.append(f"{k}=(" + " ".join(_kv(v)) + ")")
        elif isinstance(v, list):
            out.append(f"{k}=(" + " ".join(_atom(x) for x in v) + ")")
        else:
            out.append(f"{k}={_atom(v)}")
    return out


def _compact(spec: dict) -> str:
    spec = content_only(spec)
    parts = ["(doc"] + _kv(spec, skip=("entities", "events", "relations", "discourse"))
    for e in spec.get("entities", []):
        parts.append("(ent " + " ".join([_atom(e.get("id", "_")), _atom(e.get("type", "_"))]
                                        + _kv(e, skip=("id", "type"))) + ")")
    events = {ev.get("id"): ev for ev in spec.get("events", [])}
    order = spec.get("discourse", {}).get("event_order") or list(events)
    order = [i for i in order if i in events] + [i for i in events if i not in order]
    for i in order:
        ev = events[i]
        parts.append("(ev " + " ".join([_atom(ev.get("id", "_")), _atom(ev.get("predicate", "_"))]
                                       + _kv(ev, skip=("id", "predicate"))) + ")")
    for r in spec.get("relations", []):
        parts.append("(rel " + " ".join(_atom(r.get(k, "_")) for k in ("type", "from", "to")) + ")")
    disc = {k: v for k, v in spec.get("discourse", {}).items() if k != "event_order"}
    if disc:
        parts.append("(disc " + " ".join(_kv(disc)) + ")")
    return " ".join(parts) + ")"


def serialize_spec(spec: dict, fmt: str = "compact") -> str:
    """One content spec -> one line of training text (``fmt`` = ``json`` or ``compact``)."""
    if fmt == "json":
        return json.dumps(content_only(spec), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if fmt == "compact":
        return _compact(spec)
    raise ValueError(f"unknown format {fmt!r}")


# --------------------------------------------------------------------------------------------------------------
# Parse-derived frames (Bible fallback)

ROLE_OF_DEPREL = {
    "nsubj": "agent",
    "csubj": "agent",
    "nsubj:pass": "theme",
    "obj": "theme",
    "iobj": "recipient",
    "ccomp": "content",
    "xcomp": "content",
    "obl": "obl",
    "obl:agent": "agent",
    "obl:tmod": "time",
    "obl:npmod": "obl",
    "advmod": "manner",
}

_PERSON = {("1", "Sing"): "SPEAKER", ("1", "Plur"): "SPEAKER+", ("2", "Sing"): "ADDRESSEE",
           ("2", "Plur"): "ADDRESSEE+"}


def _arg_label(sent: Sentence, w) -> str:
    if w.upos == "PRON":
        p = _PERSON.get((w.feats.get("Person", ""), w.feats.get("Number", "")))
        if p:
            return p
        return "THEY" if w.feats.get("Number") == "Plur" else "IT"
    lemma = w.lemma.lower() if w.lemma not in ("_", "") else w.form.lower()
    return lemma + ("+" if w.feats.get("Number") == "Plur" else "")


def frames_from_sentence(sent: Sentence) -> list[dict]:
    """Predicate-argument frames for every verbal (or copular) predicate in a UD-parsed sentence.

    Each frame: ``{"id", "predicate", "time", "neg"?, "mood"?, <role>: label, ...}``. Arguments are the lemma of
    the argument's head word (``+`` marks plural, pronouns become person labels). Obliques are keyed by their
    adposition (``obl_in``). Clause links (``advcl``, ``conj``, ``acl``, ``ccomp``) point to frame ids, so the
    serialization keeps who-did-what-to-whom and the clause structure but no word order or inflection.
    """
    words = {w.id: w for w in sent.words}
    preds = [w for w in sent.words
             if w.upos == "VERB" or any(c.head == w.id and c.deprel == "cop" for c in sent.words)]
    fid = {p.id: f"F{i + 1}" for i, p in enumerate(preds)}
    frames = []
    for p in preds:
        kids = [c for c in sent.words if c.head == p.id]
        frame: dict[str, Any] = {"id": fid[p.id], "predicate": p.lemma.lower() if p.lemma not in ("_", "") else p.form.lower()}
        if p.upos != "VERB":
            frame["predicate"] = "be:" + frame["predicate"]
        tense_src = [p] + [c for c in kids if c.upos == "AUX"]
        tense = next((t.feats.get("Tense") for t in tense_src if t.feats.get("Tense")), None)
        if any(c.lemma.lower() in ("will", "shall") for c in kids if c.upos == "AUX"):
            tense = "Fut"
        frame["time"] = {"Past": "past", "Fut": "future"}.get(tense or "", "present")
        if p.feats.get("Mood") == "Imp":
            frame["mood"] = "imperative"
        for c in kids:
            if c.deprel == "advmod" and (c.feats.get("Polarity") == "Neg" or c.lemma.lower() in ("not", "never", "n't")):
                frame["neg"] = "yes"
                continue
            if c.id in fid and c.deprel in ("advcl", "conj", "ccomp", "xcomp", "parataxis"):
                mark = next((m.lemma.lower() for m in sent.words if m.head == c.id and m.deprel in ("mark", "cc")),
                            None)
                frame.setdefault("links", []).append(f"{c.deprel.split(':')[0]}{'_' + mark if mark else ''}:{fid[c.id]}")
                continue
            role = ROLE_OF_DEPREL.get(c.deprel)
            if role is None or (role == "manner" and c.upos != "ADV"):
                continue
            if role == "obl":
                case = next((m.lemma.lower() for m in sent.words if m.head == c.id and m.deprel == "case"), None)
                role = f"obl_{case}" if case else "obl"
            label = _arg_label(sent, c)
            frame[role] = label if role not in frame else f"{frame[role]}&{label}"
        frames.append(frame)
    # relative clauses / clausal modifiers of nouns: attach to the frame that owns the noun
    for p in preds:
        if p.deprel.startswith("acl") and p.head in words:
            noun = words[p.head]
            owner = words.get(noun.head)
            while owner is not None and owner.id not in fid:
                owner = words.get(owner.head)
            if owner is not None:
                f = next(f for f in frames if f["id"] == fid[owner.id])
                f.setdefault("links", []).append(f"rel_{_arg_label(sent, noun)}:{fid[p.id]}")
    return frames


def serialize_frames(frames: list[dict], fmt: str = "compact") -> str:
    """Frames of one verse -> one line of training text."""
    if fmt == "json":
        return json.dumps(frames, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if fmt == "compact":
        parts = []
        for f in frames:
            parts.append("(" + " ".join([f["id"], _atom(f["predicate"])] + _kv(f, skip=("id", "predicate"))) + ")")
        return " ".join(parts)
    raise ValueError(f"unknown format {fmt!r}")
