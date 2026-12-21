"""The 50-language sample with scripts and language-ID labels.

Keys and ISO 15924 scripts must match ``typology/config/languages.csv`` (the
revised sample of Dec 20, 2026); a test checks this.

``glotlid`` is the label GlotLID v3 predicts (ISO 639-3 + ISO 15924 script);
``script`` is the ISO 15924 code used by the script check. Labels marked
``verify`` are a best guess at the variety the corpus will use and must be
checked against GlotLID's label list and the language table in ``data/``
before a live run. ``name`` is the English exonym used in the generation
instruction (the only English the generator sees besides the instruction).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    key: str          # short key used in paths and configs
    name: str         # name used in the instruction to the generator
    glotlid: str      # GlotLID label, e.g. "hin_Deva"
    script: str       # ISO 15924
    verify: bool = False

    @property
    def iso639_3(self) -> str:
        return self.glotlid.split("_")[0]


_ROWS = [
    ("eng", "English", "eng_Latn", "Latn"),
    ("deu", "German", "deu_Latn", "Latn"),
    ("spa", "Spanish", "spa_Latn", "Latn"),
    ("por", "Portuguese", "por_Latn", "Latn"),
    ("fra", "French", "fra_Latn", "Latn"),
    ("rus", "Russian", "rus_Cyrl", "Cyrl"),
    ("pol", "Polish", "pol_Latn", "Latn"),
    ("ell", "Greek", "ell_Grek", "Grek"),
    ("hin", "Hindi", "hin_Deva", "Deva"),
    ("urd", "Urdu", "urd_Arab", "Arab"),
    ("ben", "Bengali", "ben_Beng", "Beng"),
    ("ory", "Odia", "ory_Orya", "Orya"),
    ("pes", "Persian (Iranian)", "pes_Arab", "Arab"),
    ("tam", "Tamil", "tam_Taml", "Taml"),
    ("tel", "Telugu", "tel_Telu", "Telu"),
    ("mal", "Malayalam", "mal_Mlym", "Mlym"),
    ("tur", "Turkish", "tur_Latn", "Latn"),
    ("uig", "Uyghur", "uig_Arab", "Arab"),
    ("fin", "Finnish", "fin_Latn", "Latn"),
    ("hun", "Hungarian", "hun_Latn", "Latn"),
    ("jpn", "Japanese", "jpn_Jpan", "Jpan"),
    ("kor", "Korean", "kor_Hang", "Hang"),
    ("cmn", "Mandarin Chinese (Simplified characters)", "cmn_Hani", "Hans"),
    ("mya", "Burmese", "mya_Mymr", "Mymr"),
    ("tha", "Thai", "tha_Thai", "Thai"),
    ("vie", "Vietnamese", "vie_Latn", "Latn"),
    ("ind", "Indonesian", "ind_Latn", "Latn"),
    ("jav", "Javanese", "jav_Latn", "Latn"),
    ("tgl", "Tagalog", "tgl_Latn", "Latn"),
    ("plt", "Malagasy (Plateau)", "plt_Latn", "Latn"),
    ("mri", "Maori", "mri_Latn", "Latn"),
    ("arb", "Modern Standard Arabic", "arb_Arab", "Arab"),
    ("heb", "Hebrew", "heb_Hebr", "Hebr"),
    ("amh", "Amharic", "amh_Ethi", "Ethi"),
    ("som", "Somali", "som_Latn", "Latn"),
    ("hau", "Hausa", "hau_Latn", "Latn"),
    ("swh", "Swahili", "swh_Latn", "Latn"),
    ("zul", "Zulu", "zul_Latn", "Latn"),
    ("yor", "Yoruba", "yor_Latn", "Latn"),
    ("quy", "Southern Quechua (Ayacucho)", "quy_Latn", "Latn", True),
    ("gug", "Paraguayan Guarani", "gug_Latn", "Latn", True),
    ("hat", "Haitian Creole", "hat_Latn", "Latn"),
    # added Dec 20 2026 (revised sample, typology/docs/discrepancies.md)
    ("quc", "K'iche'", "quc_Latn", "Latn"),
    ("epo", "Esperanto", "epo_Latn", "Latn"),
    ("tpi", "Tok Pisin", "tpi_Latn", "Latn"),
    ("luo", "Dholuo", "luo_Latn", "Latn"),
    ("ipk", "Inupiaq (Northwest Alaska Inupiatun)", "esk_Latn", "Latn", True),
    ("ibo", "Igbo", "ibo_Latn", "Latn"),
    ("aii", "Assyrian Neo-Aramaic (Syriac script)", "aii_Syrc", "Syrc", True),
    ("azj", "North Azerbaijani (Latin script)", "azj_Latn", "Latn"),
]

LANGUAGES: dict[str, Language] = {r[0]: Language(*r) for r in _ROWS}

# The brief's seven highest-risk languages (section 6) minus Khmer, which left the sample,
# plus the two lowest-resource additions (Inupiaq, K'iche'), Hindi and English.
BAKEOFF_LANGUAGES = ["gug", "mri", "uig", "quy", "ory", "mya", "ipk", "quc", "hin", "eng"]


def get(key: str) -> Language:
    try:
        return LANGUAGES[key]
    except KeyError:
        raise KeyError(f"unknown language key {key!r}; known: {sorted(LANGUAGES)}") from None
