"""Sentence model, CoNLL-U input/output and rendering back to text.

A :class:`Sentence` is a list of :class:`Word` objects in linear order. ``Word.id`` is the 1-based
position in the *current* order and ``Word.head`` points at another word's ``id`` (0 = root), as in
CoNLL-U (the Universal Dependencies file format). ``orig_id`` remembers the position in the parsed
source sentence, which the renderer uses to decide spacing: two words that were adjacent in the
source keep the source's spacing, everything else gets a default rule.

Every transform takes a Sentence and returns a *new* Sentence; inputs are never mutated.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

CORE_FIELDS = ("id", "form", "lemma", "upos", "xpos", "feats", "head", "deprel", "deps", "misc")

# Punctuation that attaches to the previous word (no space before) or the next word (no space after).
_NO_SPACE_BEFORE = set(",.;:!?)]}”’»…।॥%") | {"'s", "n't", "'"}
_NO_SPACE_AFTER = set("([{“‘«¿¡")


def parse_feats(text: str) -> dict[str, str]:
    if not text or text == "_":
        return {}
    out = {}
    for item in text.split("|"):
        if "=" in item:
            k, v = item.split("=", 1)
            out[k] = v
    return out


def format_feats(feats: dict[str, str]) -> str:
    if not feats:
        return "_"
    return "|".join(f"{k}={feats[k]}" for k in sorted(feats, key=str.lower))


@dataclass
class Word:
    id: int
    form: str
    lemma: str = "_"
    upos: str = "_"
    xpos: str = "_"
    feats: dict[str, str] = field(default_factory=dict)
    head: int = 0
    deprel: str = "dep"
    misc: dict[str, str] = field(default_factory=dict)
    orig_id: int | None = None
    space_after: bool = True
    space_before: bool = True  # source spacing before this word (kept for punctuation that moves)

    @property
    def base_rel(self) -> str:
        """Deprel without its subtype (``nsubj:pass`` -> ``nsubj``)."""
        return self.deprel.split(":", 1)[0]


@dataclass
class Sentence:
    words: list[Word]
    meta: dict[str, str] = field(default_factory=dict)
    init_cap: bool = False  # source sentence started with a capital letter

    # ----- construction -------------------------------------------------------------------------
    @classmethod
    def from_rows(cls, rows: Iterable[dict], meta: dict | None = None) -> Sentence:
        """Build from dict rows with CoNLL-U keys (feats/misc may be dicts or CoNLL-U strings)."""
        words = []
        rows_list = list(rows)
        for r in rows_list:
            feats = r.get("feats") or {}
            misc = r.get("misc") or {}
            if isinstance(feats, str):
                feats = parse_feats(feats)
            if isinstance(misc, str):
                misc = parse_feats(misc)
            wid = int(r["id"])
            words.append(
                Word(
                    id=wid,
                    form=r["form"],
                    lemma=r.get("lemma") or "_",
                    upos=r.get("upos") or "_",
                    xpos=r.get("xpos") or "_",
                    feats=dict(feats),
                    head=int(r.get("head") or 0),
                    deprel=r.get("deprel") or "dep",
                    misc={k: v for k, v in misc.items() if k != "SpaceAfter"},
                    orig_id=r.get("orig_id", wid),
                    space_after=r["space_after"] if "space_after" in r else misc.get("SpaceAfter") != "No",
                )
            )
        sent = cls(words, dict(meta or {}))
        sent.validate()
        for i, w in enumerate(words):
            prev = rows_list[i - 1] if i else None
            if "space_before" in rows_list[i]:
                w.space_before = bool(rows_list[i]["space_before"])
            elif prev is not None:
                w.space_before = words[i - 1].space_after
        if any(w.misc.get("SentInit") == "Yes" for w in words):
            sent.init_cap = True
        else:
            mark_sentence_initial(sent)
        return sent

    def to_rows(self) -> list[dict]:
        return [
            {
                "id": w.id, "form": w.form, "lemma": w.lemma, "upos": w.upos, "xpos": w.xpos,
                "feats": dict(w.feats), "head": w.head, "deprel": w.deprel,
                "misc": dict(w.misc), "orig_id": w.orig_id, "space_after": w.space_after, "space_before": w.space_before,
            }
            for w in self.words
        ]

    def copy(self) -> Sentence:
        return copy.deepcopy(self)

    def validate(self) -> None:
        n = len(self.words)
        for i, w in enumerate(self.words, 1):
            if w.id != i:
                raise ValueError(f"word ids must be 1..n in order, got {w.id} at position {i}")
            if not 0 <= w.head <= n or w.head == w.id:
                raise ValueError(f"bad head {w.head} for word {w.id} ({w.form!r})")

    # ----- tree helpers -------------------------------------------------------------------------
    def __len__(self) -> int:
        return len(self.words)

    def __iter__(self) -> Iterator[Word]:
        return iter(self.words)

    def word(self, wid: int) -> Word:
        return self.words[wid - 1]

    def children(self, wid: int) -> list[Word]:
        return [w for w in self.words if w.head == wid]

    def children_map(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = {w.id: [] for w in self.words}
        out[0] = []
        for w in self.words:
            out[w.head].append(w.id)
        return out

    def subtree(self, wid: int) -> list[int]:
        """Ids of ``wid`` and all its descendants, in linear order."""
        cm = self.children_map()
        out, stack = [], [wid]
        while stack:
            x = stack.pop()
            out.append(x)
            stack.extend(cm[x])
        return sorted(out)

    def roots(self) -> list[int]:
        return [w.id for w in self.words if w.head == 0]

    # ----- structural edits (return new sentences) ----------------------------------------------
    def reordered(self, order: list[int]) -> Sentence:
        """New sentence whose words are ``order`` (old ids), renumbered with heads remapped."""
        if sorted(order) != list(range(1, len(self.words) + 1)):
            raise ValueError("order must be a permutation of word ids")
        new_id = {old: i for i, old in enumerate(order, 1)}
        new_id[0] = 0
        words = []
        for old in order:
            w = copy.deepcopy(self.word(old))
            w.id = new_id[old]
            w.head = new_id[w.head]
            words.append(w)
        out = Sentence(words, dict(self.meta), self.init_cap)
        out.validate()
        return out

    def without(self, drop: set[int]) -> Sentence:
        """New sentence without the words in ``drop``. Dropped words must not head kept words."""
        for w in self.words:
            if w.id not in drop and w.head in drop:
                raise ValueError(f"cannot drop word {w.head}: it heads kept word {w.id}")
        keep = [w.id for w in self.words if w.id not in drop]
        new_id = {old: i for i, old in enumerate(keep, 1)}
        new_id[0] = 0
        words = []
        for old in keep:
            w = copy.deepcopy(self.word(old))
            w.id = new_id[old]
            w.head = new_id[w.head]
            words.append(w)
        out = Sentence(words, dict(self.meta), self.init_cap)
        out.validate()
        return out

    def inserted(self, before: int, word: Word) -> Sentence:
        """New sentence with ``word`` inserted before current id ``before`` (len+1 = append).

        ``word.head`` is given in the *current* numbering and is remapped.
        """
        n = len(self.words)
        if not 1 <= before <= n + 1:
            raise ValueError("insertion point out of range")
        shift = lambda i: i + 1 if i >= before else i
        words = []
        for w in self.words:
            w2 = copy.deepcopy(w)
            w2.id = shift(w.id)
            w2.head = shift(w.head) if w.head else 0
            words.append(w2)
        new = copy.deepcopy(word)
        new.id = before
        new.head = shift(word.head) if word.head else 0
        words.insert(before - 1, new)
        out = Sentence(words, dict(self.meta), self.init_cap)
        out.validate()
        return out


# ----- rendering --------------------------------------------------------------------------------
def _is_punct(w: Word | None) -> bool:
    return w is not None and (w.upos == "PUNCT" or w.form in _NO_SPACE_BEFORE or w.form in _NO_SPACE_AFTER)


def _default_space(left: Word, right: Word, by_orig: dict[int, Word] | None = None) -> bool:
    """Spacing between two words that were not adjacent in the source.

    Punctuation keeps its own source attachment (a danda written "word ।" stays spaced, a comma
    written "word," stays attached); otherwise a small rule applies. A source attachment only
    counts when it was to a word: a ")" or "." that was unspaced only because more punctuation
    or the end of the sentence followed it (``meetings).``) is spaced before a moved word, so a
    reordering never glues two words together (``meetings)this``).
    """
    by_orig = by_orig or {}
    if right.upos == "PUNCT" or right.form in _NO_SPACE_BEFORE:
        if right.orig_id is not None:
            src_left = by_orig.get(right.orig_id - 1)
            if right.space_before or src_left is not None and not _is_punct(src_left):
                return right.space_before
        return right.form not in _NO_SPACE_BEFORE
    if left.upos == "PUNCT" or left.form in _NO_SPACE_AFTER:
        if left.orig_id is not None:
            src_right = by_orig.get(left.orig_id + 1)
            if left.space_after or src_right is not None and not _is_punct(src_right):
                return left.space_after
        return left.form not in _NO_SPACE_AFTER
    return True


def _is_cased(text: str) -> bool:
    return any(c.isalpha() and c.lower() != c.upper() for c in text)


def render(sent: Sentence) -> str:
    """Linearize a sentence to text.

    Spacing: words adjacent in the source keep the source spacing; other pairs follow a small
    punctuation rule. Casing (for cased scripts): if the sentence-initial word changed, the old
    initial word is lowercased (unless it is a proper noun or "I") and the new one capitalized.
    """
    words = [copy.copy(w) for w in sent.words]
    if not words:
        return ""
    _recase(words, sent.init_cap)
    by_orig = {w.orig_id: w for w in words if w.orig_id is not None}
    parts = []
    for k, w in enumerate(words):
        parts.append(w.form)
        if k + 1 < len(words):
            nxt = words[k + 1]
            if w.orig_id is not None and nxt.orig_id == w.orig_id + 1:
                space = w.space_after
            else:
                space = _default_space(w, nxt, by_orig)
            if space:
                parts.append(" ")
    return "".join(parts)


def _first_alpha(words: list[Word]) -> int | None:
    for i, w in enumerate(words):
        if any(c.isalpha() for c in w.form):
            return i
    return None


def _recase(words: list[Word], init_cap: bool) -> None:
    i = _first_alpha(words)
    if i is None or not init_cap:
        return
    first = words[i]
    if first.misc.get("SentInit") == "Yes" or not _is_cased(first.form):
        return  # the source's first word is still first (or the script has no case)
    old = next((w for w in words if w.misc.get("SentInit") == "Yes"), None)
    if old is not None and old.upos != "PROPN" and old.form != "I" and not old.form.isupper():
        old.form = old.form[0].lower() + old.form[1:]
    if first.form[:1].islower():
        first.form = first.form[0].upper() + first.form[1:]


def mark_sentence_initial(sent: Sentence) -> Sentence:
    """Tag the first alphabetic word of a freshly parsed sentence (used by :func:`render`)."""
    i = _first_alpha(sent.words)
    if i is not None and sent.words[i].form[:1].isupper():
        sent.words[i].misc["SentInit"] = "Yes"
        sent.init_cap = True
    return sent


# ----- CoNLL-U input/output ---------------------------------------------------------------------
def _parse_block(lines: list[str]) -> Sentence:
    meta: dict[str, str] = {}
    rows = []
    mwt_end: dict[int, bool] = {}  # last word id of a multi-word token -> token SpaceAfter
    for line in lines:
        if line.startswith("#"):
            body = line[1:].strip()
            if "=" in body:
                k, v = body.split("=", 1)
                meta[k.strip()] = v.strip()
            continue
        cols = line.split("\t")
        if len(cols) != 10:
            raise ValueError(f"expected 10 columns: {line!r}")
        if "-" in cols[0]:
            a, b = (int(x) for x in cols[0].split("-"))
            space = parse_feats(cols[9]).get("SpaceAfter") != "No"
            for k in range(a, b):
                mwt_end[k] = False
            mwt_end[b] = space
            continue
        if "." in cols[0]:
            continue  # empty nodes (enhanced UD) are ignored
        row = dict(zip(CORE_FIELDS, cols))
        rows.append(row)
    sent = Sentence.from_rows(rows, meta)
    for w in sent.words:
        if w.id in mwt_end:
            w.space_after = mwt_end[w.id]
    return sent


def read_conllu(path: str | Path) -> Iterator[Sentence]:
    block: list[str] = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if not line.strip():
                if block:
                    yield _parse_block(block)
                    block = []
            else:
                block.append(line)
    if block:
        yield _parse_block(block)


def parse_conllu_string(text: str) -> list[Sentence]:
    out, block = [], []
    for line in text.splitlines():
        if not line.strip():
            if block:
                out.append(_parse_block(block))
                block = []
        else:
            block.append(line)
    if block:
        out.append(_parse_block(block))
    return out


def format_conllu(sent: Sentence) -> str:
    lines = [f"# {k} = {v}" for k, v in sent.meta.items()]
    for w in sent.words:
        misc = dict(w.misc)
        if not w.space_after:
            misc["SpaceAfter"] = "No"
        lines.append("\t".join([
            str(w.id), w.form, w.lemma, w.upos, w.xpos, format_feats(w.feats),
            str(w.head), w.deprel, "_", format_feats(misc),
        ]))
    return "\n".join(lines) + "\n"


def write_conllu(sents: Iterable[Sentence], path: str | Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for s in sents:
            f.write(format_conllu(s))
            f.write("\n")
