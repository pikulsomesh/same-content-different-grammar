"""Automatic checks on generated text (brief section 8d, step 4).

* script: share of letters in the expected ISO 15924 script (Unicode names);
* language ID: GlotLID (fastText) top label and probability, if the model is
  available locally (``pip install fasttext`` and download ``model.bin`` from
  the Hugging Face repo ``cis-lmu/glotlid``);
* length: sentence count against the spec, and UTF-8 bytes against the English
  realization of the same spec divided by the language's expected byte premium;
* leakage: spec identifiers, placeholders, JSON or meta-commentary in the text.
"""

from __future__ import annotations

import hashlib
import random
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any

from .languages import Language

# ISO 15924 -> Unicode character-name prefixes that count as "in script".
SCRIPT_PREFIXES: dict[str, tuple[str, ...]] = {
    "Latn": ("LATIN",), "Cyrl": ("CYRILLIC",), "Grek": ("GREEK",), "Armn": ("ARMENIAN",),
    "Deva": ("DEVANAGARI",), "Arab": ("ARABIC",), "Beng": ("BENGALI",), "Orya": ("ORIYA",),
    "Taml": ("TAMIL",), "Telu": ("TELUGU",), "Mlym": ("MALAYALAM",), "Geor": ("GEORGIAN",),
    "Jpan": ("CJK", "HIRAGANA", "KATAKANA"), "Kore": ("HANGUL", "CJK"), "Hang": ("HANGUL", "CJK"), "Hans": ("CJK",),
    "Hani": ("CJK",), "Mymr": ("MYANMAR",), "Thai": ("THAI",), "Khmr": ("KHMER",),
    "Hebr": ("HEBREW",), "Ethi": ("ETHIOPIC",), "Syrc": ("SYRIAC",),
}

SENTENCE_END = re.compile(r"[.!?]+[\"'”’»)]*(?:\s|$)|[。！？।॥။።؟۔។៕]+[」』”’»)]*\s*|\n+")
# Thai marks sentence boundaries with spaces, not punctuation: skip the sentence-count check.
NO_SENTENCE_PUNCT = {"Thai"}
LEAK_PATTERNS = {
    "name_slot": re.compile(r"NAME_\d"),
    "entity_or_event_id": re.compile(r"(?<![A-Za-z0-9])[EV]\d{1,2}(?![A-Za-z0-9])"),
    "concept_id": re.compile(r"(?<![A-Za-z0-9])C\d{2,4}(?![0-9])|[Cc]oncepticon"),
    "json": re.compile(r"[{}\[\]]\s*\"|```"),
    "meta": re.compile(r"(?i)\b(specification|here is|translation|as requested|content spec)\b"),
}


_KNOWN_WORDS = {w for ws in SCRIPT_PREFIXES.values() for w in ws}


def _script_of(ch: str) -> str | None:
    try:
        name = unicodedata.name(ch)
    except ValueError:
        return None
    if name.startswith("COMBINING"):
        return None
    word = name.split(" ", 1)[0]
    return word if word in _KNOWN_WORDS else "OTHER"


def script_profile(text: str) -> dict[str, float]:
    """Share of letters per Unicode script word (LATIN, CYRILLIC, CJK, ...)."""
    counts: dict[str, int] = {}
    for ch in text:
        if unicodedata.category(ch)[0] not in "LM":
            continue
        s = _script_of(ch)
        if s is None:
            continue
        counts[s] = counts.get(s, 0) + 1
    total = sum(counts.values()) or 1
    return {k: round(v / total, 4) for k, v in sorted(counts.items(), key=lambda kv: -kv[1])}


def script_share(text: str, script: str) -> float:
    """Share of letters whose Unicode block word (LATIN, CJK, HANGUL, ...) belongs to ``script``."""
    prof = script_profile(text)
    return round(sum(v for k, v in prof.items() if k in SCRIPT_PREFIXES[script]), 4)


def count_sentences(text: str) -> int:
    parts = [p for p in SENTENCE_END.split(text.strip()) if p and p.strip()]
    return len(parts)


def leakage(text: str) -> list[str]:
    return [k for k, rx in LEAK_PATTERNS.items() if rx.search(text)]


def ascii_word_share(text: str) -> float:
    words = re.findall(r"\w+", text)
    if not words:
        return 0.0
    return round(sum(1 for w in words if w.isascii() and not w.isdigit()) / len(words), 4)


@lru_cache(maxsize=2)
def _glotlid(model_path: str):
    import fasttext  # optional dependency

    return fasttext.load_model(model_path)


def glotlid_predict(text: str, model_path: str, k: int = 3) -> list[tuple[str, float]]:
    model = _glotlid(model_path)
    labels, probs = model.predict(" ".join(text.split()), k=k)
    return [(lab.replace("__label__", ""), round(float(p), 4)) for lab, p in zip(labels, probs)]


@dataclass
class CheckResult:
    script_share: float
    script_ok: bool
    sentences: int
    sentences_expected: int
    length_ok: bool
    leaks: list[str]
    ascii_word_share: float
    langid: list[tuple[str, float]] | None = None
    langid_ok: bool | None = None
    byte_ratio: float | None = None
    byte_ratio_ok: bool | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.problems

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["passed"] = self.passed
        return d


def check_text(text: str, lang: Language, expected_sentences: int, *,
               glotlid_model: str | None = None, english_bytes: int | None = None,
               byte_premium: float | None = None, min_script_share: float = 0.95,
               min_langid_prob: float = 0.5, sentence_tolerance: float = 0.5,
               premium_tolerance: float = 1.6, check_sentences: bool = True) -> CheckResult:
    share = script_share(text, lang.script)
    n = count_sentences(text)
    lo, hi = expected_sentences * (1 - sentence_tolerance), expected_sentences * (1 + sentence_tolerance)
    length_ok = not check_sentences or lang.script in NO_SENTENCE_PUNCT or lo <= n <= hi
    r = CheckResult(script_share=share, script_ok=share >= min_script_share, sentences=n,
                    sentences_expected=expected_sentences, length_ok=length_ok,
                    leaks=leakage(text), ascii_word_share=ascii_word_share(text))
    if not text.strip():
        r.problems.append("empty")
    if not r.script_ok:
        r.problems.append(f"script {lang.script} share {share:.2f} < {min_script_share}")
    if not r.length_ok:
        r.problems.append(f"{n} sentences, expected ~{expected_sentences}")
    if r.leaks:
        r.problems.append("leak: " + ",".join(r.leaks))
    if lang.script != "Latn" and r.ascii_word_share > 0.05:
        r.problems.append(f"{r.ascii_word_share:.0%} ASCII words in a {lang.script}-script text")
    if glotlid_model:
        r.langid = glotlid_predict(text, glotlid_model)
        top, p = r.langid[0]
        r.langid_ok = top == lang.glotlid and p >= min_langid_prob
        if not r.langid_ok:
            r.problems.append(f"langid {top} ({p:.2f}), expected {lang.glotlid}")
    if english_bytes and byte_premium:
        r.byte_ratio = round(len(text.encode()) / english_bytes, 3)
        rel = r.byte_ratio / byte_premium
        r.byte_ratio_ok = 1 / premium_tolerance <= rel <= premium_tolerance
        if not r.byte_ratio_ok:
            r.problems.append(f"byte ratio {r.byte_ratio} vs expected premium {byte_premium}")
    return r


# ------------------------------------------------------------- mock text
_ALPHABETS = {
    "Latn": "abcdefghijklmnopqrstuvwxyz", "Cyrl": "абвгдежзиклмнопрстуфхцчшыэюя",
    "Grek": "αβγδεζηθικλμνξοπρστυφχψω", "Armn": "աբգդեզէըթժիլխծկհձղճմյնշոչպջռսվտրցւփքօֆ",
    "Deva": "कखगघचछजझटठडढणतथदधनपफबभमयरलवशसह", "Arab": "ابتثجحخدذرزسشصضطظعغفقكلمنهوي",
    "Beng": "কখগঘচছজঝটঠডঢণতথদধনপফবভমযরলশষসহ", "Orya": "କଖଗଘଚଛଜଝଟଠଡଢଣତଥଦଧନପଫବଭମଯରଲଶଷସହ",
    "Taml": "கஙசஞடணதநபமயரலவழளறன", "Telu": "కఖగఘచఛజఝటఠడఢణతథదధనపఫబభమయరలవశషసహ",
    "Mlym": "കഖഗഘചഛജഝടഠഡഢണതഥദധനപഫബഭമയരലവശഷസഹ", "Geor": "აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ",
    "Jpan": "あいうえおかきくけこさしすせそたちつてとなにぬねの", "Kore": "가나다라마바사아자차카타파하",
    "Hang": "가나다라마바사아자차카타파하",
    "Hans": "的一是不了人我在有他这中大来上国个到说们", "Mymr": "ကခဂဃငစဆဇဈညဋဌဍဎဏတထဒဓနပဖဗဘမယရလဝသဟ",
    "Thai": "กขคฆงจฉชซญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮ", "Khmr": "កខគឃងចឆជឈញដឋឌឍណតថទធនបផពភមយរលវសហឡអ",
    "Hebr": "אבגדהוזחטיכלמנסעפצקרשת", "Syrc": "ܐܒܓܕܗܘܙܚܛܝܟܠܡܢܣܥܦܨܩܪܫܬ", "Ethi": "ሀለሐመሠረሰሸቀበተቸኀነኘአከኸወዐዘዠየደጀገጠጨጰጸፀፈፐ",
}
_STOP = {"Hans": "。", "Jpan": "。", "Deva": "।", "Beng": "।", "Orya": "।", "Mymr": "။", "Khmr": "។", "Ethi": "።"}


def sample_text_in_script(script: str, sentences: int, seed: str = "") -> str:
    """Pseudo-text for dry runs: random 'words' from the script's letters."""
    rng = random.Random(hashlib.sha256(f"{script}:{seed}".encode()).hexdigest())
    abc = _ALPHABETS.get(script, _ALPHABETS["Latn"])
    stop = _STOP.get(script, ".")
    sep = "" if script in ("Hans", "Jpan", "Thai", "Khmr", "Mymr") else " "
    out = []
    for _ in range(sentences):
        words = ["".join(rng.choice(abc) for _ in range(rng.randint(2, 7))) for _ in range(rng.randint(4, 10))]
        out.append(sep.join(words) + stop)
    return " ".join(out)
