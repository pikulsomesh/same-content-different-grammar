#!/usr/bin/env python3
"""Build the content-identical Bible corpus for the 50-language Bible arm.

Three steps, each a subcommand (``all`` runs them in order):

``fetch``
    Download the translations listed in ``selection.csv`` from two pinned sources and write each
    as a verse-reference-aligned text file (one line per entry of eBible's ``vref.txt``, the
    "original" versification) under ``data/raw/bible/aligned/<lang>.txt``.

    * ``ebible``: the BibleNLP eBible corpus (https://github.com/BibleNLP/ebible). Files are
      already vref-aligned. ``<range>`` marks a verse whose text was merged into the verse before.
    * ``bible-corpus``: Christodoulopoulos & Steedman (2015), "A massively parallel corpus: the
      Bible in 100 languages" (https://github.com/christos-c/bible-corpus), used only for
      languages eBible lacks. XML is converted to the same layout, with the few English-style
      (KJV) New Testament (NT) verse numbers remapped to the original versification.

``align``
    Build alignment units shared by every language. A unit is one verse, or several consecutive
    verses when *any* language merges them (``<range>``) or when versification traditions split
    the material differently. A unit is kept only if every language has text for every verse in
    it (the verse intersection). Output: ``data/processed/bible/units.tsv`` and
    ``data/processed/bible/aligned/<lang>.txt`` (line i = unit i in every language).

``split``
    Hold out whole books as the test set (``test_books.txt``) and the dev set (``dev_books.txt``)
    and write ``data/processed/bible/<lang>/{train,dev,test}.txt`` plus matching ``*_ids.txt``.
    Line i of a split file is the same unit in every language.

Scope: if any selected translation lacks the Old Testament (OT), the whole corpus is NT only
(``--scope auto``), so content stays identical. Deuterocanonical books are never used.

Standard library only. Raw and processed data are git-ignored; only this script and the small
metadata files beside it are committed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DEFAULT_SELECTION = HERE / "selection.csv"
DEFAULT_TEST_BOOKS = HERE / "test_books.txt"
DEFAULT_DEV_BOOKS = HERE / "dev_books.txt"
DEFAULT_EXTRAS = HERE / "extras.csv"
# Second translations of sample languages for gate G3 (code ``<lang>__<translation id>``).
DEFAULT_EXTRA_TRANSLATIONS = HERE / "extra_translations.csv"
DEFAULT_RAW = REPO / "data" / "raw" / "bible"
DEFAULT_OUT = REPO / "data" / "processed" / "bible"

# Pinned source revisions, so every run downloads byte-identical inputs.
EBIBLE_SHA = "2bde52b4c2cfd7056cf4ed07c48969647df79744"
BIBLE_CORPUS_SHA = "44e5fca1bfb369a5da2ee23ebc6f421c88489c5c"
EBIBLE_RAW = f"https://raw.githubusercontent.com/BibleNLP/ebible/{EBIBLE_SHA}"
BIBLE_CORPUS_RAW = f"https://raw.githubusercontent.com/christos-c/bible-corpus/{BIBLE_CORPUS_SHA}"

RANGE = "<range>"

OT_BOOKS = (
    "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA "
    "JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL"
).split()
NT_BOOKS = (
    "MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN "
    "2JN 3JN JUD REV"
).split()
CANON = OT_BOOKS + NT_BOOKS

# bible-corpus book ids that differ from the USFM codes eBible uses.
BIBLE_CORPUS_BOOKS = {
    "MAR": "MRK", "JOH": "JHN", "PHI": "PHP", "JAM": "JAS", "1JO": "1JN", "2JO": "2JN",
    "3JO": "3JN", "EZE": "EZK", "JOE": "JOL", "NAH": "NAM", "SON": "SNG",
}

# Verses that versification traditions divide differently (original vs English/KJV numbering).
# Each group always becomes one unit, so a language that numbers the material differently
# still contributes identical content. Only NT groups matter for the Bible arm.
VERSIFICATION_GROUPS = [
    ("ACT 19:40", "ACT 19:41"),
    ("2CO 13:12", "2CO 13:13"),
    ("3JN 1:14", "3JN 1:15"),
    ("REV 12:18", "REV 13:1"),
]
# Verses that modern critical editions omit; a translation lacking one has genuinely different
# content, so such a gap is never treated as a merged verse.
TEXTUAL_VARIANT_VERSES = frozenset(
    "MAT 17:21|MAT 18:11|MAT 23:14|MRK 7:16|MRK 9:44|MRK 9:46|MRK 11:26|MRK 15:28|LUK 17:36|"
    "LUK 23:17|JHN 5:4|ACT 8:37|ACT 15:34|ACT 24:7|ACT 28:29|ROM 16:24".split("|")
    + [f"MRK 16:{v}" for v in range(9, 21)]  # longer ending of Mark
    + ["JHN 7:53"] + [f"JHN 8:{v}" for v in range(1, 12)]  # pericope adulterae
)
# Longest run of missing verses that may be read as a merge in bible-corpus texts.
MAX_IMPLICIT_MERGE = 4
# KJV -> original versification for bible-corpus NT texts. Value None means "append to the
# previous mapped verse" (its content is part of a merged group above).
KJV_REMAP = {
    "2CO 13:13": "2CO 13:12",  # KJV 13:12+13 = original 13:12
    "2CO 13:14": "2CO 13:13",
    "3JN 1:15": "3JN 1:14",
}


# --------------------------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------------------------

_WS = re.compile(r"\s+")
_LEADING_HEADING = re.compile(r"^\s*\[[^\]]{1,200}\]\s*")


# Invisible layout characters with no linguistic content. The Burmese edition puts U+200B between every
# syllable (22% of its bytes) and Thai uses it as a word-break hint; left in, they inflate byte counts
# and make the BPE pre-tokenizer split at every syllable. ZWNJ/ZWJ (U+200C/U+200D) are kept: Persian,
# Urdu and the Indic scripts use them to choose letter forms.
_STRIP = dict.fromkeys(map(ord, "\u200b\ufeff\u200e\u200f"))


def normalize(text: str) -> str:
    """NFC-normalize, drop invisible layout marks (ZWSP, BOM, LRM, RLM) and collapse whitespace."""
    return _WS.sub(" ", unicodedata.normalize("NFC", text).translate(_STRIP)).strip()


def book_of(ref: str) -> str:
    return ref.split(" ", 1)[0]


def read_vref(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]


def read_selection(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    codes = [r["lang"] for r in rows]
    dupes = [c for c, n in Counter(codes).items() if n > 1]
    if dupes:
        raise SystemExit(f"duplicate languages in selection: {dupes}")
    return rows


def read_extras(args) -> list[dict]:
    """Extra controlled variants (e.g. a same-text script control, or a second translation for G3).
    They are aligned to the units of the main sample and never change them; they are not part of the
    50-language sample. ``--extras`` takes one or more CSV files, comma separated."""
    paths = [Path(p) for p in (getattr(args, "extras", "") or "").split(",") if p.strip()]
    rows = []
    for path in paths:
        if path.exists():
            rows += read_selection(path)
    codes = [r["lang"] for r in rows]
    dupes = sorted(c for c, n in Counter(codes).items() if n > 1)
    if dupes:
        raise SystemExit(f"duplicate extra codes across {', '.join(map(str, paths))}: {dupes}")
    main = {r["lang"] for r in read_selection(Path(args.selection))}
    clash = sorted(main & set(codes))
    if clash:
        raise SystemExit(f"extras reuse main-sample language codes: {clash}")
    for r in rows:
        base, sep, tid = r["lang"].partition("__")
        if sep and (base not in main or tid != r.get("translation_id")):
            raise SystemExit(f"extra translation {r['lang']!r} must be <sample lang>__<translation_id>")
    return rows


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# Editions that append the KJV-style epistle subscriptions ("Written from Rome ... by Tychicus") to the
# final verse of a Pauline epistle or Hebrews. They are not Bible text, so they are cut. The rule is
# narrow: only these languages, only the last verse of these books, and only a trailing segment that
# names the writing (Portuguese "escrita", after the closing "Amém"; Thai a bracketed note with เขียน).
SUBSCRIPTION_BOOKS = frozenset("ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB".split())
SUBSCRIPTION_PATTERNS = {
    # everything after the last "Amém." / "Amém!" when that tail says the letter was "escrita"
    "por": re.compile(r"(?<=Amém[.!])(?=(?:(?!Amém).)*\b[Ee]scrita\b)(?:(?!Amém).)*$"),
    # a final bracketed note that says the letter was written (เขียน)
    "tha": re.compile(r"\s*\[[^\[\]]*เขียน[^\[\]]*\]$"),
}


def strip_subscriptions(lang: str, lines: list[str], vref: list[str]) -> tuple[list[str], list[str]]:
    """Cut epistle subscriptions from the last verse of each book in ``SUBSCRIPTION_BOOKS``.
    Returns the new lines and the refs that were changed."""
    pat = SUBSCRIPTION_PATTERNS.get(lang)
    if pat is None:
        return lines, []
    last = {}
    for i, r in enumerate(vref):
        if book_of(r) in SUBSCRIPTION_BOOKS:
            last[book_of(r)] = i
    lines, changed = list(lines), []
    for i in last.values():
        if i < len(lines) and lines[i] and lines[i] != RANGE:
            new = pat.sub("", lines[i]).strip()
            if new != lines[i]:
                lines[i] = new
                changed.append(vref[i])
    return lines, changed


# --------------------------------------------------------------------------------------------
# fetch
# --------------------------------------------------------------------------------------------


def download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as resp, open(tmp, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    tmp.replace(dest)
    return dest


def bible_corpus_to_vref(xml_text: str, vref: list[str], strip_headings: bool = True) -> list[str]:
    """Convert a bible-corpus (CES XML) Bible to lines aligned with ``vref``.

    bible-corpus has no merged-verse marker: a translation that combines verses (common in
    Amharic, for example) puts the text under the first verse and omits the rest. So a verse that
    is missing while the previous verse of the same chapter has text becomes ``<range>``, except
    for known textual-variant verses, which stay empty. NT verse numbers in English (KJV) versification are
    remapped to the original versification (see ``KJV_REMAP``); remapped text is appended to the
    target verse.
    """
    index = {ref: i for i, ref in enumerate(vref)}
    lines = [""] * len(vref)
    root = ET.fromstring(xml_text)
    for seg in root.iter("seg"):
        seg_id = seg.get("id", "")
        parts = seg_id.split(".")
        if len(parts) != 4 or parts[0] != "b":
            continue
        book = BIBLE_CORPUS_BOOKS.get(parts[1], parts[1])
        ref = f"{book} {parts[2]}:{parts[3]}"
        ref = KJV_REMAP.get(ref, ref)
        text = normalize("".join(seg.itertext()))
        if strip_headings:
            text = _LEADING_HEADING.sub("", text)
        if not text or ref not in index:
            continue
        i = index[ref]
        lines[i] = f"{lines[i]} {text}".strip()
    i = 1
    while i < len(lines):
        if lines[i] or not lines[i - 1] or lines[i - 1] == RANGE:
            i += 1
            continue
        chapter = vref[i - 1].split(":")[0]
        j = i
        while j < len(lines) and not lines[j] and vref[j].split(":")[0] == chapter:
            j += 1
        run = range(i, j)
        if len(run) <= MAX_IMPLICIT_MERGE and not any(vref[k] in TEXTUAL_VARIANT_VERSES for k in run):
            for k in run:
                lines[k] = RANGE
        i = max(j, i + 1)
    return lines


# Deterministic, lossless transforms that derive an extra from another language's text, keyed by
# the ``file`` column of an extras row whose ``source`` is ``derived``.
DERIVED_TRANSFORMS = {"translit:arabic-latin": ("scdg.arabic_translit", "romanize", "deromanize")}


def derive_lines(row: dict, aligned: Path) -> list[str]:
    """Lines of a derived extra: the twin's fetched lines (``same_text_as``) passed through a
    registered lossless transform. ``<range>`` and empty verses are kept as they are, so the
    extra has exactly the twin's verses and merges. Every line is checked to invert exactly."""
    import importlib

    if row["file"] not in DERIVED_TRANSFORMS:
        raise SystemExit(f"{row['lang']}: unknown derived transform {row['file']!r}")
    if not row.get("same_text_as"):
        raise SystemExit(f"{row['lang']}: a derived extra needs same_text_as")
    mod_name, fwd_name, inv_name = DERIVED_TRANSFORMS[row["file"]]
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))  # stdlib-only module; no install needed
    mod = importlib.import_module(mod_name)
    fwd, inv = getattr(mod, fwd_name), getattr(mod, inv_name)
    src = (aligned / f"{row['same_text_as']}.txt").read_text(encoding="utf-8").split("\n")
    if src and src[-1] == "":
        src.pop()
    out = []
    for i, t in enumerate(src):
        if not t or t == RANGE:
            out.append(t)
            continue
        y = fwd(t)
        if inv(y) != t or normalize(y) != y:
            raise SystemExit(f"{row['lang']}: line {i + 1} does not invert exactly")
        out.append(y)
    return out


def cmd_fetch(args) -> None:
    raw = Path(args.raw)
    vref_path = download(f"{EBIBLE_RAW}/metadata/vref.txt", raw / "ebible" / "vref.txt")
    vref = read_vref(vref_path)
    aligned = raw / "aligned"
    aligned.mkdir(parents=True, exist_ok=True)
    for row in read_selection(Path(args.selection)) + read_extras(args):
        lang, src, fname = row["lang"], row["source"], row["file"]
        if src == "ebible":
            path = download(f"{EBIBLE_RAW}/corpus/{fname}", raw / "ebible" / fname)
            lines = path.read_text(encoding="utf-8").split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            if len(lines) != len(vref):
                raise SystemExit(f"{fname}: {len(lines)} lines, expected {len(vref)}")
            lines = [RANGE if ln.strip() == RANGE else normalize(ln) for ln in lines]
        elif src == "bible-corpus":
            path = download(f"{BIBLE_CORPUS_RAW}/bibles/{fname}", raw / "bible-corpus" / fname)
            lines = bible_corpus_to_vref(path.read_text(encoding="utf-8"), vref)
        elif src == "derived":
            lines = derive_lines(row, aligned)
        else:
            raise SystemExit(f"{lang}: unknown source {src!r}")
        (aligned / f"{lang}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        nt = sum(1 for r, t in zip(vref, lines) if book_of(r) in NT_BOOKS and t and t != RANGE)
        print(f"{lang}: {src}/{fname} NT verses with text: {nt}", file=sys.stderr)


# --------------------------------------------------------------------------------------------
# align
# --------------------------------------------------------------------------------------------


def has_ot(lines: list[str], vref: list[str], min_fraction: float = 0.9) -> bool:
    ot = [t for r, t in zip(vref, lines) if book_of(r) in OT_BOOKS]
    filled = sum(1 for t in ot if t)
    return bool(ot) and filled / len(ot) >= min_fraction


# A chapter is a copy of another when at least this share of its verses (and at least
# DUP_CHAPTER_MIN_VERSES verses) have text identical to verses of one other chapter. The Zulu source
# repeats EPH 2 as EPH 3 and ROM 11 as ROM 12, so those verses carry the wrong content.
DUP_CHAPTER_MIN_SHARE = 0.5
DUP_CHAPTER_MIN_VERSES = 3


def chapter_of(ref: str) -> str:
    return ref.split(":", 1)[0]


def duplicate_chapters(lines: list[str], vref: list[str], idx: list[int]) -> list[dict]:
    """Chapters of one language whose verse texts largely repeat another chapter's.

    For each chapter C the verses whose exact text also occurs in some other chapter C' are counted
    per C'. C is flagged when, for one C', the count is >= ``DUP_CHAPTER_MIN_SHARE`` of C's verses
    with text (and >= ``DUP_CHAPTER_MIN_VERSES``). When two chapters flag each other, only the copy
    is kept as flagged: the one with the larger share, or the later one on a tie (the original
    comes first)."""
    where: dict[str, set] = {}
    by_chapter: dict[str, list[int]] = {}
    order = {}
    for i in idx:
        t = lines[i]
        if not t or t == RANGE:
            continue
        c = chapter_of(vref[i])
        order.setdefault(c, len(order))
        where.setdefault(t, set()).add(c)
        by_chapter.setdefault(c, []).append(i)
    best = {}
    for c, ii in by_chapter.items():
        counts = Counter(c2 for i in ii for c2 in where[lines[i]] - {c})
        if not counts:
            continue
        c2, n = max(counts.items(), key=lambda kv: (kv[1], -order[kv[0]]))
        share = n / len(ii)
        if n >= DUP_CHAPTER_MIN_VERSES and share >= DUP_CHAPTER_MIN_SHARE:
            best[c] = {"chapter": c, "copy_of": c2, "identical_verses": n, "verses": len(ii),
                       "share": round(share, 3)}
    out = []
    for c, d in best.items():
        other = best.get(d["copy_of"])
        if other and other["copy_of"] == c:
            mine, theirs = (d["share"], order[c]), (other["share"], order[d["copy_of"]])
            if mine < theirs:
                continue  # c is the original; the other chapter is the copy
        out.append(d)
    return sorted(out, key=lambda d: order[d["chapter"]])


def build_units(
    texts: dict[str, list[str]], vref: list[str], books: list[str]
) -> tuple[list[dict], dict]:
    """Return kept units and a drop report.

    ``texts`` maps language -> lines aligned with ``vref``. A unit is a run of consecutive verses
    in one book. Verses are merged when any language marks a verse ``<range>`` (its text sits in
    the previous verse) and for every ``VERSIFICATION_GROUPS`` pair. A unit is kept only if every
    language has non-empty text for every verse of the unit (``<range>`` counts as present).
    A unit that touches a chapter some language duplicates from another chapter
    (``duplicate_chapters``) is dropped in every language.
    """
    book_set = set(books)
    idx = [i for i, r in enumerate(vref) if book_of(r) in book_set]
    dup_chapters = {}
    for lang, lines in texts.items():
        found = duplicate_chapters(lines, vref, idx)
        if found:
            dup_chapters[lang] = found
    bad_chapters = {d["chapter"] for found in dup_chapters.values() for d in found}
    # join[k] = True means verse idx[k] is merged with verse idx[k-1].
    join = [False] * len(idx)
    for lines in texts.values():
        for k, i in enumerate(idx):
            if k and lines[i] == RANGE and book_of(vref[idx[k - 1]]) == book_of(vref[i]):
                join[k] = True
    ref_pos = {vref[i]: k for k, i in enumerate(idx)}
    for group in VERSIFICATION_GROUPS:
        ks = [ref_pos[r] for r in group if r in ref_pos]
        for k in ks:
            if k != min(ks):
                for j in range(min(ks) + 1, k + 1):
                    join[j] = True

    groups: list[list[int]] = []
    for k, i in enumerate(idx):
        if join[k] and groups:
            groups[-1].append(i)
        else:
            groups.append([i])

    kept, dropped_by = [], Counter()
    n_dropped = 0
    dup_dropped: list[str] = []
    for g in groups:
        if any(chapter_of(vref[i]) in bad_chapters for i in g):
            dup_dropped.append(unit_id([vref[i] for i in g]))
            continue
        missing = [lang for lang, lines in texts.items() if any(not lines[i] for i in g)]
        # A unit whose first verse is <range> in some language has no anchor text: drop it.
        orphan = [lang for lang, lines in texts.items() if lines[g[0]] == RANGE]
        bad = sorted(set(missing) | set(orphan))
        if bad:
            n_dropped += 1
            dropped_by.update(bad)
            continue
        unit_text = {
            lang: normalize(" ".join(lines[i] for i in g if lines[i] != RANGE))
            for lang, lines in texts.items()
        }
        kept.append({"verses": [vref[i] for i in g], "text": unit_text})
    report = {
        "candidate_units": len(groups),
        "kept_units": len(kept),
        "dropped_units": n_dropped,
        "merged_units": sum(1 for u in kept if len(u["verses"]) > 1),
        "drops_involving_language": dict(dropped_by.most_common()),
        "duplicate_chapters": dup_chapters,
        "duplicate_chapter_dropped_units": dup_dropped,
    }
    for lang, found in dup_chapters.items():
        for d in found:
            print(f"{lang}: {d['chapter']} repeats {d['copy_of']} ({d['identical_verses']}/{d['verses']} "
                  "verses identical); its units are dropped in every language", file=sys.stderr)
    return kept, report


def extra_unit_texts(lines: list[str], vref: list[str], units: list[dict]) -> tuple[list[str], list[str]]:
    """Text of an extra variant for each fixed unit, and the ids of units it cannot fill.

    A unit cannot be filled if the variant lacks a verse of it, or if the unit's first verse is
    ``<range>`` in the variant (its text then sits in the previous unit)."""
    index = {r: i for i, r in enumerate(vref)}
    texts, missing = [], []
    for u in units:
        vals = [lines[index[v]] for v in u["verses"]]
        if any(not t for t in vals) or vals[0] == RANGE:
            missing.append(unit_id(u["verses"]))
            texts.append("")
        else:
            texts.append(normalize(" ".join(t for t in vals if t != RANGE)))
    return texts, missing


def unit_id(verses: list[str]) -> str:
    first, last = verses[0], verses[-1]
    if first == last:
        return first
    b, cv = last.split(" ", 1)
    if b == book_of(first) and cv.split(":")[0] == first.split(" ", 1)[1].split(":")[0]:
        return f"{first}-{cv.split(':')[1]}"
    return f"{first}-{cv}"


def cmd_align(args) -> None:
    raw, out = Path(args.raw), Path(args.out)
    vref = read_vref(raw / "ebible" / "vref.txt")
    langs = [r["lang"] for r in read_selection(Path(args.selection))]
    texts, subscriptions = {}, {}
    for lang in langs:
        lines = (raw / "aligned" / f"{lang}.txt").read_text(encoding="utf-8").split("\n")
        texts[lang] = lines[: len(vref)]
        if len(texts[lang]) != len(vref):
            raise SystemExit(f"{lang}: aligned file shorter than vref")
        texts[lang], changed = strip_subscriptions(lang, texts[lang], vref)
        if changed:
            subscriptions[lang] = changed
    if args.scope == "auto":
        nt_only = [lang for lang in langs if not has_ot(texts[lang], vref)]
        scope = "nt" if nt_only else "full"
    else:
        nt_only, scope = [], args.scope
    books = NT_BOOKS if scope == "nt" else CANON
    units, report = build_units(texts, vref, books)
    report.update({"scope": scope, "languages": len(langs), "nt_only_languages": nt_only,
                   "subscriptions_stripped": subscriptions})

    (out / "aligned").mkdir(parents=True, exist_ok=True)
    with open(out / "units.tsv", "w", encoding="utf-8") as fh:
        fh.write("unit_id\tbook\tn_verses\tverses\n")
        for u in units:
            v = u["verses"]
            fh.write(f"{unit_id(v)}\t{book_of(v[0])}\t{len(v)}\t{','.join(v)}\n")
    stats = {}
    for lang in langs:
        lines = [u["text"][lang] for u in units]
        (out / "aligned" / f"{lang}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        body = "\n".join(lines)
        stats[lang] = {
            "chars": len(body),
            "utf8_bytes": len(body.encode("utf-8")),
            "whitespace_tokens": len(body.split()),
        }
    report["per_language"] = stats
    extras = {}
    for row in read_extras(args):
        lang = row["lang"]
        lines = (raw / "aligned" / f"{lang}.txt").read_text(encoding="utf-8").split("\n")[: len(vref)]
        twin = row.get("same_text_as", "")
        if twin:
            # Same translation in another script: a verse empty here but merged (<range>) in the
            # twin is the same merge left unmarked in this file.
            lines = [RANGE if not t and texts[twin][i] == RANGE else t for i, t in enumerate(lines)]
        texts_x, missing = extra_unit_texts(lines, vref, units)
        if missing:
            raise SystemExit(
                f"extra {lang} cannot fill {len(missing)} units (first: {missing[:5]}); "
                "extras must cover every unit of the main sample"
            )
        (out / "aligned" / f"{lang}.txt").write_text("\n".join(texts_x) + "\n", encoding="utf-8")
        body = "\n".join(texts_x)
        extras[lang] = {"chars": len(body), "utf8_bytes": len(body.encode("utf-8")),
                        "whitespace_tokens": len(body.split())}
    report["extras"] = extras
    (out / "align_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(
        f"scope={scope} kept {report['kept_units']}/{report['candidate_units']} units "
        f"({report['merged_units']} merged); NT-only languages: {', '.join(nt_only) or 'none'}",
        file=sys.stderr,
    )


# --------------------------------------------------------------------------------------------
# split
# --------------------------------------------------------------------------------------------


def read_test_books(path: Path) -> list[str]:
    books = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            books.append(line)
    unknown = [b for b in books if b not in CANON]
    if unknown:
        raise SystemExit(f"unknown book codes in {path}: {unknown}")
    return books


SPLITS = ("train", "dev", "test")


def assign_splits(books: list[str], test_books: set[str], dev_books: set[str]) -> list[str]:
    overlap = test_books & dev_books
    if overlap:
        raise SystemExit(f"books in both test and dev: {sorted(overlap)}")
    return ["test" if b in test_books else "dev" if b in dev_books else "train" for b in books]


def cmd_split(args) -> None:
    out = Path(args.out)
    test_books = set(read_test_books(Path(args.test_books)))
    dev_books = set(read_test_books(Path(args.dev_books))) if args.dev_books else set()
    rows = (out / "units.tsv").read_text(encoding="utf-8").splitlines()[1:]
    ids = [r.split("\t")[0] for r in rows]
    which = assign_splits([r.split("\t")[1] for r in rows], test_books, dev_books)
    split_ids = {s: [u for u, w in zip(ids, which) if w == s] for s in SPLITS}
    for s in ("train", "test") + (("dev",) if dev_books else ()):
        if not split_ids[s]:
            raise SystemExit(f"{s} split is empty; check the book lists against the scope")
    langs = sorted(p.stem for p in (out / "aligned").glob("*.txt"))
    extras = set(json.loads((out / "align_report.json").read_text()).get("extras", {}))
    manifest = {
        "test_books": sorted(test_books),
        "dev_books": sorted(dev_books),
        **{f"n_{s}": len(split_ids[s]) for s in SPLITS},
        **{f"{s}_ids_sha256": hashlib.sha256("\n".join(split_ids[s]).encode()).hexdigest()
           for s in SPLITS},
        "languages": {},
        "extras": {},
    }
    for lang in langs:
        lines = (out / "aligned" / f"{lang}.txt").read_text(encoding="utf-8").split("\n")[: len(ids)]
        d = out / lang
        d.mkdir(parents=True, exist_ok=True)
        entry = {}
        for s in SPLITS:
            if s == "dev" and not dev_books:
                continue
            text = [ln for ln, w in zip(lines, which) if w == s]
            (d / f"{s}.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
            (d / f"{s}_ids.txt").write_text("\n".join(split_ids[s]) + "\n", encoding="utf-8")
            entry[f"{s}_sha256"] = sha256(d / f"{s}.txt")
            entry[f"{s}_utf8_bytes"] = (d / f"{s}.txt").stat().st_size
        manifest["extras" if lang in extras else "languages"][lang] = entry
    (out / "split_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    n = len(ids)
    print(" ".join(f"{s} {len(split_ids[s])} units ({len(split_ids[s]) / n:.1%})" for s in SPLITS),
          file=sys.stderr)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("fetch", "align", "split", "all"):
        p = sub.add_parser(name)
        p.add_argument("--selection", default=str(DEFAULT_SELECTION))
        p.add_argument("--raw", default=str(DEFAULT_RAW))
        p.add_argument("--out", default=str(DEFAULT_OUT))
        p.add_argument("--scope", choices=["auto", "nt", "full"], default="auto")
        p.add_argument("--extras", default=f"{DEFAULT_EXTRAS},{DEFAULT_EXTRA_TRANSLATIONS}",
                       help="comma-separated CSVs of extra variants aligned to the main units; '' for none")
        p.add_argument("--test-books", default=str(DEFAULT_TEST_BOOKS))
        p.add_argument("--dev-books", default=str(DEFAULT_DEV_BOOKS),
                       help="book list for the dev split; pass an empty string for no dev split")
    args = ap.parse_args(argv)
    if args.cmd in ("fetch", "all"):
        cmd_fetch(args)
    if args.cmd in ("align", "all"):
        cmd_align(args)
    if args.cmd in ("split", "all"):
        cmd_split(args)


if __name__ == "__main__":
    main()
