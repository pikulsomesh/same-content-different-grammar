"""Script transforms for Hindi: Devanagari -> Latin (ISO 15919) and Devanagari -> IPA.

Both are text -> text and need no parse. Self-contained tables, no third-party dependency.

- :func:`romanize` is a spelling-faithful transliteration (ISO 15919 letters): it keeps the
  inherent vowel everywhere (परमेश्वर -> paramēśvara), so it changes only the writing system. It is
  lossless (:func:`deromanize` inverts it on NFC text): ISO 15919's diaeresis marks vowel hiatus
  (कइ kaï vs कै kai, कउआ kaüā vs कौआ kauā) and its separator ":" splits a bare consonant from a
  following vowel or from an h that would read as aspiration (क्ह k:ha vs ख kha, क्अ k:a vs क ka).
  The danda becomes "|" and the double danda "‖" (ASCII "." also occurs in the text); Devanagari
  digits, ZWJ/ZWNJ, stray virama/nukta and unmapped Devanagari characters are kept unchanged.
- :func:`ipa` is a broad phonemic transcription (International Phonetic Alphabet) with the usual
  rule-based schwa deletion (परमेश्वर -> pərmeːʃʋər). It is an approximation: compounds and some
  loanwords get schwa deletion wrong; this is reported as a limitation, not hidden.

:func:`ipa` (lossy anyway) turns the danda (।, ॥) into "." and Devanagari digits into ASCII digits.
"""

from __future__ import annotations

import re
import unicodedata

VIRAMA = "\u094d"
NUKTA = "\u093c"
ANUSVARA = "\u0902"
CANDRABINDU = "\u0901"
VISARGA = "\u0903"

# consonant -> (ISO 15919, IPA, place) ; place is used for homorganic nasals in IPA
CONSONANTS = {
    "क": ("k", "k", "vel"), "ख": ("kh", "kʰ", "vel"), "ग": ("g", "ɡ", "vel"), "घ": ("gh", "ɡʱ", "vel"),
    "ङ": ("ṅ", "ŋ", "vel"),
    "च": ("c", "t͡ʃ", "pal"), "छ": ("ch", "t͡ʃʰ", "pal"), "ज": ("j", "d͡ʒ", "pal"), "झ": ("jh", "d͡ʒʱ", "pal"),
    "ञ": ("ñ", "ɲ", "pal"),
    "ट": ("ṭ", "ʈ", "ret"), "ठ": ("ṭh", "ʈʰ", "ret"), "ड": ("ḍ", "ɖ", "ret"), "ढ": ("ḍh", "ɖʱ", "ret"),
    "ण": ("ṇ", "ɳ", "ret"),
    "त": ("t", "t̪", "den"), "थ": ("th", "t̪ʰ", "den"), "द": ("d", "d̪", "den"), "ध": ("dh", "d̪ʱ", "den"),
    "न": ("n", "n", "den"),
    "प": ("p", "p", "lab"), "फ": ("ph", "pʰ", "lab"), "ब": ("b", "b", "lab"), "भ": ("bh", "bʱ", "lab"),
    "म": ("m", "m", "lab"),
    "य": ("y", "j", None), "र": ("r", "r", None), "ल": ("l", "l", None), "व": ("v", "ʋ", None),
    "श": ("ś", "ʃ", None), "ष": ("ṣ", "ʃ", None), "स": ("s", "s", None), "ह": ("h", "ɦ", None),
    "ळ": ("ḷ", "ɭ", None),
}
NUKTA_CONSONANTS = {
    "क": ("q", "q"), "ख": ("k͟h", "x"), "ग": ("ġ", "ɣ"), "ज": ("z", "z"), "फ": ("f", "f"),
    "ड": ("ṛ", "ɽ"), "ढ": ("ṛh", "ɽʱ"), "य": ("ẏ", "j"),
}
STOP_PLACES = {"vel": "ŋ", "pal": "ɲ", "ret": "ɳ", "den": "n̪", "lab": "m"}
STOPS = {c for c, (_, ipa, place) in CONSONANTS.items() if place and ipa not in ("ŋ", "ɲ", "ɳ", "n", "m")}

# independent vowel, dependent sign (matra) -> (ISO 15919, IPA)
VOWELS = {
    "अ": ("a", "ə"), "आ": ("ā", "aː"), "इ": ("i", "ɪ"), "ई": ("ī", "iː"), "उ": ("u", "ʊ"),
    "ऊ": ("ū", "uː"), "ऋ": ("r̥", "rɪ"), "ए": ("ē", "eː"), "ऐ": ("ai", "ɛː"), "ओ": ("ō", "oː"),
    "औ": ("au", "ɔː"), "ऑ": ("ô", "ɔ"), "ऍ": ("ê", "æ"),
}
MATRAS = {
    "ा": "आ", "ि": "इ", "ी": "ई", "ु": "उ", "ू": "ऊ", "ृ": "ऋ", "े": "ए", "ै": "ऐ", "ो": "ओ",
    "ौ": "औ", "ॉ": "ऑ", "ॅ": "ऍ",
}
PUNCT_MAP = {"।": ".", "॥": ".", "॰": "."}
ROMAN_PUNCT = {"।": "|", "॥": "\u2016"}  # distinct from ASCII ".", which the Hindi Bible uses
ROMAN_SEP = ":"  # ISO 15919 separator
HIATUS = {"इ": "\u00ef", "उ": "\u00fc"}  # ï ü after a written a (ISO 15919 diaeresis)
DIGITS = {chr(0x0966 + i): str(i) for i in range(10)}

_DEVA_RUN = re.compile(r"[\u0900-\u097F\u200c\u200d]+")


# ----- segmentation --------------------------------------------------------------------------
def _segments(word: str, keep_joiners: bool = False) -> list[tuple[str, str, str]]:
    """Split a Devanagari run into (kind, key, extra) segments.

    kinds: "C" consonant (extra = following vowel key, "" for virama, "INH" for inherent vowel),
    "V" independent vowel, "N" anusvara/candrabindu, "H" visarga, "O" other.
    """
    word = unicodedata.normalize("NFC", word)
    if not keep_joiners:
        word = word.replace("\u200c", "").replace("\u200d", "")
    # decompose precomposed nukta letters (क़ etc.) into base + nukta
    word = "".join(unicodedata.normalize("NFD", c) if "\u0958" <= c <= "\u095f" else c for c in word)
    segs = []
    i = 0
    while i < len(word):
        c = word[i]
        if c in CONSONANTS:
            key = c
            i += 1
            if i < len(word) and word[i] == NUKTA:
                key = c + NUKTA
                i += 1
            if i < len(word) and word[i] == VIRAMA:
                segs.append(("C", key, ""))
                i += 1
            elif i < len(word) and word[i] in MATRAS:
                segs.append(("C", key, MATRAS[word[i]]))
                i += 1
            else:
                segs.append(("C", key, "INH"))
        elif c in VOWELS:
            segs.append(("V", c, ""))
            i += 1
        elif c in (ANUSVARA, CANDRABINDU):
            segs.append(("N", c, ""))
            i += 1
        elif c == VISARGA:
            segs.append(("H", c, ""))
            i += 1
        else:
            segs.append(("O", c, ""))
            i += 1
    return segs


def _cons(key: str, idx: int) -> str:
    if key.endswith(NUKTA):
        return NUKTA_CONSONANTS.get(key[0], CONSONANTS[key[0]][:2])[idx]
    return CONSONANTS[key][idx]


def _other(c: str) -> str:
    return PUNCT_MAP.get(c, DIGITS.get(c, "" if c in (VIRAMA, NUKTA) else c))


# ----- romanization ----------------------------------------------------------------------------
def _roman_cons(key: str) -> str:
    if key.endswith(NUKTA) and key[0] not in NUKTA_CONSONANTS:
        return CONSONANTS[key[0]][0] + NUKTA  # no ISO letter: keep the nukta so nothing merges
    return _cons(key, 0)


ROMAN_CONSONANTS = {_roman_cons(c) for c in CONSONANTS} | {v[0] for v in NUKTA_CONSONANTS.values()}
ROMAN_VOWELS = {v[0] for v in VOWELS.values()}


def _needs_sep(bare: str, nxt: str) -> bool:
    """Would ``bare`` (a consonant written without vowel) run into ``nxt`` and read differently?"""
    if any(nxt.startswith(v) for v in ROMAN_VOWELS):
        return True  # क्अ would read as क, क्इ as कि
    joined = bare + nxt
    return any(u != bare and len(u) > len(bare) and joined.startswith(u) for u in ROMAN_CONSONANTS)


def _romanize_run(run: str) -> str:
    out: list[str] = []
    bare = ""  # roman consonant just written with a virama (no vowel), else ""
    ends_a = False  # last output was a written a (inherent vowel or अ)
    for kind, key, extra in _segments(run, keep_joiners=True):
        if kind == "C":
            piece = _roman_cons(key)
            vowel = "a" if extra == "INH" else VOWELS[extra][0] if extra else ""
            piece += vowel
        elif kind == "V":
            piece = HIATUS[key] if ends_a and key in HIATUS else VOWELS[key][0]
        elif kind == "N":
            piece = "ṁ" if key == ANUSVARA else "m̐"
        elif kind == "H":
            piece = "ḥ"
        else:
            piece = ROMAN_PUNCT.get(key, key)  # digits, joiners, stray signs: unchanged
        if bare and kind in ("C", "V") and _needs_sep(bare, piece):
            out.append(ROMAN_SEP)
        out.append(piece)
        bare = piece if kind == "C" and not extra else ""
        ends_a = (kind == "C" and extra == "INH") or (kind == "V" and key == "अ")
    return "".join(out)


def romanize(text: str) -> str:
    """Devanagari -> Latin script (ISO 15919 letters), keeping all other characters. Lossless on NFC text."""
    return _DEVA_RUN.sub(lambda m: _romanize_run(m.group(0)), text)


_DEROM_CONS = {_roman_cons(c): c for c in CONSONANTS}
_DEROM_CONS.update({v[0]: c + NUKTA for c, v in NUKTA_CONSONANTS.items()})
_DEROM_CONS.update({CONSONANTS[c][0] + NUKTA: c + NUKTA for c in CONSONANTS if c not in NUKTA_CONSONANTS})
_MATRA_OF = {v: m for m, v in MATRAS.items()}
_DEROM_VOWELS = {VOWELS[v][0]: v for v in VOWELS}
_DEROM_VOWELS.update({r: v for v, r in HIATUS.items()})
_DEROM_OTHER = {"ṁ": ANUSVARA, "m̐": CANDRABINDU, "ḥ": VISARGA}
_DEROM_OTHER.update({r: d for d, r in ROMAN_PUNCT.items()})
_DEROM_UNITS = sorted([(u, "C") for u in _DEROM_CONS] + [(u, "V") for u in _DEROM_VOWELS]
                      + [(u, "O") for u in _DEROM_OTHER], key=lambda x: -len(x[0]))


def _match(text: str, i: int) -> tuple[str, str] | None:
    for u, kind in _DEROM_UNITS:
        if text.startswith(u, i):
            return u, kind
    return None


def deromanize(text: str) -> str:
    """Inverse of :func:`romanize` (``deromanize(romanize(x)) == x`` for NFC ``x``; checked in the build)."""
    out: list[str] = []
    pend = ""  # roman consonant waiting for its vowel
    i = 0
    while i < len(text):
        m = _match(text, i)
        if pend and m and m[1] == "V" and m[0] not in HIATUS.values():
            cons = _DEROM_CONS[pend]
            vowel = _DEROM_VOWELS[m[0]]
            out.append(cons if vowel == "अ" else cons + _MATRA_OF[vowel])
            pend = ""
            i += len(m[0])
            continue
        if pend:
            nxt = _match(text, i + 1) if text[i] == ROMAN_SEP else None
            out.append(_DEROM_CONS[pend] + VIRAMA)
            if nxt and nxt[1] in ("C", "V") and _needs_sep(pend, text[i + 1:i + 1 + 8]):
                pend = ""
                i += 1  # separator written by romanize
                continue
            pend = ""
        if m is None:
            out.append(text[i])
            i += 1
        elif m[1] == "C":
            pend = m[0]
            i += len(m[0])
        else:
            out.append(_DEROM_VOWELS[m[0]] if m[1] == "V" else _DEROM_OTHER[m[0]])
            i += len(m[0])
    if pend:
        out.append(_DEROM_CONS[pend] + VIRAMA)
    return "".join(out)


# ----- IPA ---------------------------------------------------------------------------------------
def _phones(run: str) -> list[dict]:
    """Phone list with flags: each item {"p": str, "v": bool, "schwa": bool, "seg": consonant key}."""
    ph: list[dict] = []
    for kind, key, extra in _segments(run):
        if kind == "C":
            ph.append({"p": _cons(key, 1), "v": False, "schwa": False, "key": key})
            if extra == "INH":
                ph.append({"p": "ə", "v": True, "schwa": True})
            elif extra:
                ph.append({"p": VOWELS[extra][1], "v": True, "schwa": False})
        elif kind == "V":
            ph.append({"p": VOWELS[key][1], "v": True, "schwa": key == "अ"})
        elif kind == "N":
            ph.append({"p": "NAS", "v": False, "schwa": False, "nas": key})
        elif kind == "H":
            ph.append({"p": "ɦ", "v": False, "schwa": False})
        else:
            ph.append({"p": _other(key), "v": False, "schwa": False, "other": True})
    return ph


def _delete_schwas(ph: list[dict]) -> list[dict]:
    """Rule-based schwa deletion (after Ohala 1983; Choudhury, Basu & Sarkar 2004).

    1. A word-final inherent schwa is deleted unless the word has only one syllable.
    2. Scanning right to left, an inherent schwa in the context V C _ C V is deleted.
    Only inherent schwas written by a consonant (not अ) are deleted.
    """
    is_v = lambda x: x["v"]
    is_c = lambda x: not x["v"] and not x.get("other") and x["p"] != "NAS"
    nvowels = sum(1 for x in ph if is_v(x))
    keep = [True] * len(ph)
    last = len(ph) - 1
    while last >= 0 and ph[last].get("other"):
        last -= 1
    if last > 0 and ph[last]["schwa"] and is_c(ph[last - 1]) and nvowels > 1:
        keep[last] = False
    for i in range(last - 1, 1, -1):
        if not (ph[i]["schwa"] and keep[i] and is_c(ph[i - 1])):
            continue
        # V C _ : vowel before the consonant
        if not is_v(ph[i - 2]) or not keep[i - 2]:
            continue
        # _ C V : next kept segment is a consonant followed by a kept vowel
        j = i + 1
        if j < len(ph) and ph[j]["p"] == "NAS":
            continue
        if j + 1 >= len(ph) or not is_c(ph[j]):
            continue
        k = j + 1
        if not (is_v(ph[k]) and keep[k]):
            continue
        keep[i] = False
    return [x for x, k in zip(ph, keep) if k]


def _ipa_run(run: str) -> str:
    ph = _delete_schwas(_phones(run))
    out: list[str] = []
    for i, x in enumerate(ph):
        if x["p"] != "NAS":
            out.append(x["p"])
            continue
        nxt = ph[i + 1] if i + 1 < len(ph) else None
        prev_vowel = i > 0 and ph[i - 1]["v"]
        if x["nas"] == ANUSVARA and nxt is not None and nxt.get("key") in STOPS:
            out.append(STOP_PLACES[CONSONANTS[nxt["key"]][2]])
        elif prev_vowel:
            out.append("\u0303")  # nasalized vowel
        else:
            out.append("ŋ" if nxt is None else "n")
    return unicodedata.normalize("NFC", "".join(out))


def ipa(text: str) -> str:
    """Devanagari Hindi -> broad IPA with schwa deletion, keeping all other characters."""
    return _DEVA_RUN.sub(lambda m: _ipa_run(m.group(0)), text)


# ----- Vietnamese: strip written tone (linguist review Q34, supplementary) ---------------------
# The five tone diacritics; vowel-quality marks (circumflex, breve, horn) and đ are kept.
VI_TONE_MARKS = {"\u0300", "\u0301", "\u0303", "\u0309", "\u0323"}


def vi_strip_tones(text: str) -> str:
    """Remove the five Vietnamese tone marks (huyền, sắc, ngã, hỏi, nặng) and keep everything else:
    "Việt Nam" -> "Viêt Nam". Isolates written tone; the output is ambiguous by design."""
    decomposed = unicodedata.normalize("NFD", text)
    return unicodedata.normalize("NFC", "".join(c for c in decomposed if c not in VI_TONE_MARKS))
