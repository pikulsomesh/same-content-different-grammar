"""Script transforms for Hindi: Devanagari -> Latin (ISO 15919) and Devanagari -> IPA.

Both are text -> text and need no parse. Self-contained tables, no third-party dependency.

- :func:`romanize` is a spelling-faithful transliteration (ISO 15919 letters): it keeps the
  inherent vowel everywhere (परमेश्वर -> paramēśvara), so it changes only the writing system.
- :func:`ipa` is a broad phonemic transcription (International Phonetic Alphabet) with the usual
  rule-based schwa deletion (परमेश्वर -> pərmeːʃʋər). It is an approximation: compounds and some
  loanwords get schwa deletion wrong; this is reported as a limitation, not hidden.

Both turn the danda (।, ॥) into "." and Devanagari digits into ASCII digits, so punctuation and
numerals are identical across the two variants.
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
DIGITS = {chr(0x0966 + i): str(i) for i in range(10)}

_DEVA_RUN = re.compile(r"[\u0900-\u097F\u200c\u200d]+")


# ----- segmentation --------------------------------------------------------------------------
def _segments(word: str) -> list[tuple[str, str, str]]:
    """Split a Devanagari run into (kind, key, extra) segments.

    kinds: "C" consonant (extra = following vowel key, "" for virama, "INH" for inherent vowel),
    "V" independent vowel, "N" anusvara/candrabindu, "H" visarga, "O" other.
    """
    word = unicodedata.normalize("NFC", word).replace("\u200c", "").replace("\u200d", "")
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
def _romanize_run(run: str) -> str:
    out = []
    for kind, key, extra in _segments(run):
        if kind == "C":
            out.append(_cons(key, 0))
            if extra == "INH":
                out.append("a")
            elif extra:
                out.append(VOWELS[extra][0])
        elif kind == "V":
            out.append(VOWELS[key][0])
        elif kind == "N":
            out.append("ṁ" if key == ANUSVARA else "m̐")
        elif kind == "H":
            out.append("ḥ")
        else:
            out.append(_other(key))
    return "".join(out)


def romanize(text: str) -> str:
    """Devanagari -> Latin script (ISO 15919 letters), keeping all other characters."""
    return _DEVA_RUN.sub(lambda m: _romanize_run(m.group(0)), text)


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


# ----- Arabic: romanization (linguist review Q33, secondary script pair) -----------------------
# One fixed Latin string per Arabic code point, with DIN 31635 / ISO 233 letter values, so the
# text is the same, letter for letter, in another script. Short-vowel marks are transliterated
# when the source writes them; shadda doubles the preceding consonant; tatweel is dropped.
AR_LETTERS = {
    "ء": "ʾ", "آ": "ʾā", "أ": "ʾ", "ؤ": "ʾ", "إ": "ʾ", "ئ": "ʾ", "ا": "ā", "ب": "b", "ة": "ẗ",
    "ت": "t", "ث": "ṯ", "ج": "ǧ", "ح": "ḥ", "خ": "ḫ", "د": "d", "ذ": "ḏ", "ر": "r", "ز": "z",
    "س": "s", "ش": "š", "ص": "ṣ", "ض": "ḍ", "ط": "ṭ", "ظ": "ẓ", "ع": "ʿ", "غ": "ġ", "ف": "f",
    "ق": "q", "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "و": "w", "ى": "ỳ", "ي": "y",
    "ٱ": "ā", "پ": "p", "چ": "č", "ڤ": "v", "گ": "g",
    "\u064e": "a", "\u064f": "u", "\u0650": "i", "\u064b": "an", "\u064c": "un", "\u064d": "in",
    "\u0652": "", "\u0670": "ā", "\u0640": "",
    "،": ",", "؛": ";", "؟": "?", "٪": "%", "«": "«", "»": "»",
}
AR_DIGITS = {chr(0x0660 + i): str(i) for i in range(10)} | {chr(0x06F0 + i): str(i) for i in range(10)}
SHADDA = "\u0651"


AR_MARKS = {"\u064e", "\u064f", "\u0650", "\u064b", "\u064c", "\u064d", "\u0652", "\u0670", SHADDA}


def ar_romanize(text: str) -> str:
    """Arabic script -> Latin, letter by letter (see :data:`AR_LETTERS`).

    Marks are read per letter, so shadda doubles the consonant before its vowel whatever order the
    marks are stored in (Unicode puts fatha before shadda): سَّ -> ssa."""
    out: list[str] = []
    chars = unicodedata.normalize("NFC", text)
    i = 0
    while i < len(chars):
        c = chars[i]
        j = i + 1
        marks = []
        while j < len(chars) and chars[j] in AR_MARKS:
            marks.append(chars[j])
            j += 1
        if c in AR_LETTERS:
            base = AR_LETTERS[c]
        else:
            base = AR_DIGITS.get(c, c)
        out.append(base)
        if SHADDA in marks:
            out.append(base)
        out.extend(AR_LETTERS[m] for m in marks if m != SHADDA)
        i = j
    return "".join(out)
