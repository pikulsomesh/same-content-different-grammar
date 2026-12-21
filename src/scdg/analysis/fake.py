"""Synthetic ("fake") results with known effects, for testing the analysis before real runs exist.

Nothing here is data. The language table below is a coarse, provisional coding of
the brief's 50-language sample (section 6) used only to give the fake results a
realistic structure; the real table comes from ``typology/`` after checking WALS and
Grambank. Translation styles, byte premiums and pro-drop values are invented.

Generative model (log bits per byte of content, final checkpoint)::

    log bpb[l, v, s] = log(2.0) + b_bp * log(byte_premium[l]) + morph[l] + style[l]
                       + u_family + u_lang + tok_effect + e_verse:lang + e_seed + e
    bits[l, v, s, f] = content_bytes[v] * bpb * (1 + A * exp(-f / tau[l]))

Word order has zero effect by construction (H1 true); agglutinative languages are 5%
harder than fusional ones under both tokenizers (so H2's gap does not vanish); the
counterfactual variants have the speed and final effects listed in ``CF_EFFECTS``.
Runs are written in the trainer's run-directory format (``meta.json``, ``curve.jsonl``
with per-verse bits at every checkpoint, ``verse_bits.tsv``). ``truth.json`` records
every parameter so tests can check that the pipeline recovers them.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pandas as pd

# lang, name, family, word_order, morphology, script_type, gender, pro_drop
_LANGS = """\
eng,English,Indo-European,SVO,isolating,alphabet,0,0
deu,German,Indo-European,no-dominant,fusional,alphabet,3,0
spa,Spanish,Indo-European,SVO,fusional,alphabet,2,1
por,Portuguese,Indo-European,SVO,fusional,alphabet,2,1
fra,French,Indo-European,SVO,fusional,alphabet,2,0
rus,Russian,Indo-European,SVO,fusional,alphabet,3,1
pol,Polish,Indo-European,SVO,fusional,alphabet,3,1
ell,Greek,Indo-European,SVO,fusional,alphabet,3,1
hye,Armenian,Indo-European,SOV,agglutinative,alphabet,0,1
cym,Welsh,Indo-European,VSO,fusional,alphabet,2,1
hin,Hindi,Indo-European,SOV,fusional,abugida,2,1
urd,Urdu,Indo-European,SOV,fusional,abjad,2,1
ben,Bengali,Indo-European,SOV,fusional,abugida,0,1
ory,Odia,Indo-European,SOV,fusional,abugida,0,1
pes,Persian,Indo-European,SOV,isolating,abjad,0,1
tam,Tamil,Dravidian,SOV,agglutinative,abugida,3,1
tel,Telugu,Dravidian,SOV,agglutinative,abugida,3,1
mal,Malayalam,Dravidian,SOV,agglutinative,abugida,3,1
tur,Turkish,Turkic,SOV,agglutinative,alphabet,0,1
kaz,Kazakh,Turkic,SOV,agglutinative,alphabet,0,1
uig,Uyghur,Turkic,SOV,agglutinative,abjad,0,1
khk,Mongolian,Mongolic,SOV,agglutinative,alphabet,0,1
fin,Finnish,Uralic,SVO,agglutinative,alphabet,0,1
hun,Hungarian,Uralic,no-dominant,agglutinative,alphabet,0,1
eus,Basque,Basque (isolate),SOV,agglutinative,alphabet,0,1
kat,Georgian,Kartvelian,SOV,agglutinative,alphabet,0,1
jpn,Japanese,Japonic,SOV,agglutinative,logographic,0,1
kor,Korean,Koreanic,SOV,agglutinative,alphabet,0,1
cmn,Mandarin,Sino-Tibetan,SVO,isolating,logographic,0,1
mya,Burmese,Sino-Tibetan,SOV,isolating,abugida,0,1
tha,Thai,Kra-Dai,SVO,isolating,abugida,0,1
vie,Vietnamese,Austroasiatic,SVO,isolating,alphabet,0,1
khm,Khmer,Austroasiatic,SVO,isolating,abugida,0,1
ind,Indonesian,Austronesian,SVO,agglutinative,alphabet,0,1
jav,Javanese,Austronesian,SVO,agglutinative,alphabet,0,1
tgl,Tagalog,Austronesian,VSO,agglutinative,alphabet,0,1
mlg,Malagasy,Austronesian,VOS,agglutinative,alphabet,0,1
mri,Māori,Austronesian,VSO,isolating,alphabet,0,1
arb,Arabic,Afro-Asiatic,VSO,root-and-pattern,abjad,2,1
mlt,Maltese,Afro-Asiatic,SVO,root-and-pattern,alphabet,2,1
heb,Hebrew,Afro-Asiatic,SVO,root-and-pattern,abjad,2,1
amh,Amharic,Afro-Asiatic,SOV,root-and-pattern,abugida,2,1
som,Somali,Afro-Asiatic,SOV,agglutinative,alphabet,2,1
hau,Hausa,Afro-Asiatic,SVO,isolating,alphabet,2,1
swh,Swahili,Niger-Congo,SVO,agglutinative,alphabet,15,1
zul,Zulu,Niger-Congo,SVO,agglutinative,alphabet,15,1
yor,Yoruba,Niger-Congo,SVO,isolating,alphabet,0,1
quy,Quechua,Quechuan,SOV,agglutinative,alphabet,0,1
gug,Guarani,Tupian,SVO,polysynthetic,alphabet,0,1
hat,Haitian Creole,French-based creole,SVO,isolating,alphabet,0,0
epo,Esperanto,Artificial Language,SVO,agglutinative,alphabet,0,0
"""

# Invented byte premiums by script (bytes per unit of content relative to English).
_BP = {"alphabet": 1.1, "abjad": 1.7, "abugida": 2.6, "logographic": 0.9}
_NON_LATIN_ALPHABETS = {"rus": 1.9, "ell": 2.0, "hye": 1.9, "kaz": 1.9, "khk": 1.9, "kat": 2.4, "kor": 1.3}

UN_LANGS = ["arb", "cmn", "eng", "fra", "rus", "spa"]
OS_LANGS = ["arb", "cmn", "eng", "fra", "rus", "spa", "tur", "pes", "hun", "fin"]
# scale arm -> shift in log bits per byte of content
SCALE_ARMS = {"un-5mb": (UN_LANGS, 0.0), "un-50mb": (UN_LANGS, -0.3), "un-500mb": (UN_LANGS, -0.6),
              "os-5mb": (OS_LANGS, 0.0), "os-smax": (OS_LANGS, -0.4)}
XT_LANGS = ["eng", "deu", "spa", "fra", "por", "rus", "hin", "swh"]

# variant (named as scdg.counterfactual.build names its directories) -> (effect on natural-log final
# bits, multiplier on the learning-curve time constant), relative to the unmodified text. Every parsed
# variant, identity included, carries +0.01 parser noise.
CF_EFFECTS = {
    "eng-cf-identity": (0.01, 1.00),
    "eng-cf-sov": (0.01, 1.30),
    "eng-cf-vso": (0.01, 1.20),
    "eng-cf-postpositions": (0.01, 1.15),
    "eng-cf-case": (0.04, 1.10),
    "eng-cf-case_pron": (0.03, 1.10),
    "eng-cf-gender_add": (0.03, 1.00),
    "eng-cf-sov_case": (0.04, 1.35),
    "eng-cf-sov_case_pron": (0.03, 1.33),
    "eng-cf-prodrop": (-0.04, 1.00),
    "eng-cf-consistent_head_final": (0.03, 1.12),
    "tur-cf-identity": (0.01, 1.00),
    "tur-cf-fusionalize": (0.02, 1.05),
    "hin-cf-identity": (0.01, 1.00),
    "hin-cf-svo": (0.01, 0.90),
    "hin-cf-gender_remove": (-0.01, 1.00),
    "hin-cf-romanize": (0.01, 1.00),
    "hin-cf-ipa": (0.06, 1.10),
}
# UN-only variants: the local-shuffle positive control has a clear final cost (0.25 nats ~ 0.36 log2 bits).
# The graded doses shuffle a share p of sentences; p = 0.25 lands inside the registered sensitivity window
# (+0.070 to +0.140 log2 bits over identity: 0.083 - 0.01 = 0.073 nats = 0.105 log2 bits). Verb-final English has no
# final cost; parse noise a small one.
UN_CF_EFFECTS = {"eng-cf-localshuffle": (0.25, 1.40), "eng-cf-localshuffle_p25": (0.083, 1.10),
                 "eng-cf-localshuffle_p10": (0.035, 1.04), "eng-cf-xov": (0.01, 1.30), "eng-cf-parsenoise": (0.02, 1.02)}
UN_CF_LATE = ("eng-cf-xov", "eng-cf-localshuffle_p25", "eng-cf-localshuffle_p10", "eng-cf-parsenoise")
# H2b secondary (tur-cf-flexive): converges like fusionalize.
CF_LATE_EFFECTS = {"tur-cf-flexive": (0.025, 1.08)}
# Which UN English variants run at which size (configs/expected_runs.yaml): p10 and parse noise at 5 and 50 MB only.
UN_CF_SIZES = {"eng-cf-localshuffle_p10": ("un-5mb", "un-50mb"), "eng-cf-parsenoise": ("un-5mb", "un-50mb"),
               "eng-cf-localshuffle_p25": ("un-5mb", "un-50mb")}
PRE1950 = ["fra", "rus", "ell", "fin", "cmn", "plt", "mri"]
GOLDFISH_BIBLE = ["urd", "ory", "tam", "tel", "swh", "yor", "zul", "hat", "tgl", "mya", "amh", "quy"]
# n-gram compression baselines (one deterministic "seed"): log bits above the neural model's
NGRAM_SHIFT = {"bible-ngram-char": 0.35, "bible-ngram": 0.45}
HIGH_RISK = ["ell", "kor", "mri", "zul", "gug"]

TRUTH = dict(
    base_log_bpb=float(np.log(2.0)),
    b_byte_premium=0.30,
    morphology={"agglutinative": 0.05, "fusional": 0.0, "isolating": -0.02, "root-and-pattern": 0.03, "polysynthetic": 0.08},
    word_order=0.0,
    style={"literal": -0.02, "formal": -0.01, "meaning": 0.0},
    sd_family=0.04,
    sd_lang=0.03,
    sd_verse_lang=0.12,
    sd_seed_run=0.008,
    sd_seed_item=0.02,
    sd_translation=0.02,
    byte_tokenizer=0.06,
    curve_A=3.0,
    tau_base=0.10,
    tau_byte=1.3,
)


# Verse-level truth for the exploratory verse analysis: shared (all-language) natural-log difficulty.
VERSE_EFFECTS = dict(names_lists=0.15, narrative=-0.05, proper_noun_density=1.0, sd_shared=0.05, sd_log_freedom=0.35)
_TEST_BOOKS = [("GAL", 6), ("EPH", 6), ("PHP", 4), ("COL", 4), ("1TH", 5), ("2TH", 3), ("JAS", 5), ("1PE", 5)]


def test_verse_ids(n: int) -> list[str]:
    """``n`` verse ids spread over the eight registered test books, in the trainer's ``GAL 1:1`` style."""
    ids = []
    for b, (book, n_chap) in enumerate(_TEST_BOOKS):
        k = (b + 1) * n // len(_TEST_BOOKS) - b * n // len(_TEST_BOOKS)
        per = -(-k // n_chap)
        ids += [f"{book} {1 + j // per}:{1 + j % per}" for j in range(k)]
    return ids


def verse_truth(verse_ids: list[str], seed: int = 0) -> pd.DataFrame:
    """Content type (from data/bible/verse_sections.csv), proper-noun density, translation freedom, shared effect."""
    from .verses import SECTIONS_CSV, content_type, load_sections

    vrng = np.random.default_rng([seed, 31])
    sec = Path(__file__).resolve().parents[3] / SECTIONS_CSV
    ctype = content_type(verse_ids, load_sections(sec)) if sec.exists() else ["argument"] * len(verse_ids)
    ctype = np.array([c or "argument" for c in ctype])
    nl = ctype == "names_lists"
    pn = vrng.beta(1, 15, len(verse_ids)) + np.where(nl, vrng.uniform(0.05, 0.2, len(verse_ids)), 0.0)
    E = VERSE_EFFECTS
    shared = (E["names_lists"] * nl + E["narrative"] * (ctype == "narrative") + E["proper_noun_density"] * pn
              + vrng.normal(0, E["sd_shared"], len(verse_ids)))
    freedom = np.exp(vrng.normal(0, E["sd_log_freedom"], len(verse_ids)))
    return pd.DataFrame(dict(verse_id=verse_ids, content_type=ctype, proper_noun_density=pn.round(4),
                             shared=shared, freedom=freedom))


def language_table(rng: np.random.Generator | int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(rng)
    df = pd.read_csv(io.StringIO(_LANGS), header=None,
                     names=["lang", "name", "family", "word_order", "morphology", "script_type", "gender", "pro_drop"])
    bp = df["script_type"].map(_BP)
    for k, v in _NON_LATIN_ALPHABETS.items():
        bp[df["lang"] == k] = v
    bp[df["lang"] == "eng"] = 1.0
    jitter = np.exp(rng.normal(0, 0.08, len(df)))
    jitter[df["lang"] == "eng"] = 1.0
    df["byte_premium"] = (bp * jitter).round(3)
    df["translation_style"] = rng.choice(["meaning", "formal", "literal"], size=len(df), p=[0.6, 0.3, 0.1])
    df["gender"] = np.where(df["gender"] > 0, "present", "none")
    df["case"] = np.where(df["morphology"].isin(["agglutinative", "fusional"]) & (df["lang"] != "eng"), "present", "none")
    df["pro_drop"] = np.where(df["pro_drop"] == 1, "yes", "no")
    df["high_risk"] = df["lang"].isin(HIGH_RISK)
    df["bp_from_bible"] = df["lang"].isin(["jav", "quy", "gug", "tgl"])
    df["morph_low_confidence"] = df["lang"].isin(["ben", "ory", "pes", "mya", "hau", "gug"])
    df["edition_year"] = np.where(df["lang"].isin(PRE1950), 1910, 2010)
    df["pre1950"] = df["lang"].isin(PRE1950)
    df["goldfish_bible_risk"] = df["lang"].isin(GOLDFISH_BIBLE)
    gap_rng = np.random.default_rng(7)
    df["naturalness_gap"] = np.where(df["goldfish_bible_risk"], -0.11, 0.05) + gap_rng.normal(0, 0.03, len(df))
    df.loc[df["lang"].isin(["quc", "ipk", "aii"]), "naturalness_gap"] = np.nan
    # linguist-review alternatives, as in features_coded.csv *_alt
    df["family_alt"] = np.where(df["lang"].isin(["hat", "tpi"]), "Creole", df["family"])
    df["case_alt"] = np.where(df["lang"] == "mya", "none", df["case"])
    swap = {"ben": "agglutinative", "pes": "fusional", "ory": "agglutinative"}
    df["morphology_alt"] = [swap.get(l, m) for l, m in zip(df["lang"], df["morphology"])]
    df["flexivity"] = np.where(df["morphology"] == "fusional", 0.6, np.where(df["morphology"] == "agglutinative", 0.2, 0.3))
    df.loc[df["lang"].isin(["deu", "spa"]), "flexivity"] = np.nan
    # Writing-system covariates (typology/data/writing_system.csv): no effect in the fake truth beyond byte premium.
    df["space_separated"] = (~df["lang"].isin(["cmn", "jpn", "tha", "mya", "khm"])).astype(int)
    inv = df["script_type"].map({"alphabet": 5.0, "abjad": 6.5, "abugida": 8.5, "logographic": 10.5}).fillna(10.0)
    df["log2_grapheme_inventory"] = (inv + rng.normal(0, 0.2, len(df))).round(3)
    return df


# UTF-8 bytes per character by script type (rough; for the fake unit counts only).
_BYTES_PER_CHAR = {"alphabet": 1.04, "abjad": 1.85, "abugida": 2.8, "logographic": 3.0}
# Whitespace words per verse relative to English, by morphological type (fake unit counts only).
_WORDS_REL = {"isolating": 1.15, "fusional": 0.95, "agglutinative": 0.72, "root-and-pattern": 0.8,
              "polysynthetic": 0.55}


def unit_table(table: pd.DataFrame, content: np.ndarray, verse_ids: list[str],
               rng: np.random.Generator) -> pd.DataFrame:
    """Per-verse characters, whitespace words and UTF-8 bytes of each fake language's held-out verses.

    Bytes match the fake runs' ``bytes`` column (English bytes x byte premium); characters divide by a per-script
    bytes-per-character figure; words scale English's ~5.4 bytes per word by morphological type. Languages
    written without spaces get no word count.
    """
    rows = []
    for r in table.itertuples(index=False):
        nbytes = np.round(content * r.byte_premium)
        bpc = _BYTES_PER_CHAR.get(r.script_type, 1.5) * float(np.exp(rng.normal(0, 0.05)))
        chars = np.maximum(1, np.round(nbytes / bpc * np.exp(rng.normal(0, 0.03, len(content)))))
        wrel = _WORDS_REL.get(r.morphology, 1.0) * float(np.exp(rng.normal(0, 0.15)))
        words = np.maximum(1, np.round(content / 5.4 * wrel * np.exp(rng.normal(0, 0.08, len(content)))))
        if not int(getattr(r, "space_separated", 1)):
            words = np.full(len(content), np.nan)
        rows.append(pd.DataFrame({"lang": r.lang, "item": verse_ids, "chars": chars, "words": words, "bytes": nbytes}))
    return pd.concat(rows, ignore_index=True)


def generate(
    root: str | Path,
    n_items: int = 300,
    seeds: int = 3,
    cf_seeds: int = 5,
    n_checkpoints: int = 20,
    tokenizers: tuple[str, ...] = ("bpe", "byte"),
    langs: list[str] | None = None,
    scale: bool = True,
    counterfactual: bool = True,
    extra_translations: bool = True,
    seed: int = 0,
    seeds_500mb: int | None = None,
) -> dict:
    """Write a fake results tree under ``root`` plus ``languages.csv`` and ``truth.json`` beside it.

    ``root`` receives ``<arm>/<lang>/<tokenizer>/seed<k>/``; the language table and ground truth
    go to ``root.parent`` so they are not mistaken for runs.
    """
    root = Path(root)
    rng = np.random.default_rng(seed)
    table = language_table(rng)
    if langs is not None:
        table = table[table["lang"].isin(langs)].reset_index(drop=True)
    present = set(table["lang"])
    T = TRUTH
    fams = table["family"].unique()
    u_fam = dict(zip(fams, rng.normal(0, T["sd_family"], len(fams))))
    u_lang = dict(zip(table["lang"], rng.normal(0, T["sd_lang"], len(table))))
    tau_lang = dict(zip(table["lang"], np.exp(rng.normal(0, 0.1, len(table)))))
    row = table.set_index("lang")

    content = np.exp(rng.normal(np.log(130), 0.45, n_items))  # English bytes per verse
    verse_ids = test_verse_ids(n_items)
    # Shared verse difficulty and translation freedom (exploratory verse analysis, scdg.analysis.verses).
    # Drawn from their own generator so every other fake quantity keeps its value.
    vt = verse_truth(verse_ids, seed)
    verse_shared, freedom = vt["shared"].to_numpy(), vt["freedom"].to_numpy()
    byte_jitter: dict[str, np.ndarray] = {}
    total_steps = 100 * n_checkpoints
    steps = [0] + [total_steps * (i + 1) // n_checkpoints for i in range(n_checkpoints)]
    verse_lang: dict[str, np.ndarray] = {}

    def write_run(arm, lang, base, tok, s, shift, tau_mult, n_params):
        if base not in verse_lang:
            verse_lang[base] = rng.normal(0, T["sd_verse_lang"], n_items) * freedom
            byte_jitter[base] = np.exp(np.random.default_rng([seed, 41, len(byte_jitter)]).normal(0, 0.06, n_items)
                                       * freedom)
        r = row.loc[base]
        log_bpb = (T["base_log_bpb"] + T["b_byte_premium"] * np.log(r["byte_premium"]) + T["morphology"][r["morphology"]]
                   + T["style"][r["translation_style"]] + u_fam[r["family"]] + u_lang[base]
                   + (T["byte_tokenizer"] if tok == "byte" else 0.0) + shift + rng.normal(0, T["sd_seed_run"]))
        final = content * np.exp(log_bpb + verse_shared + verse_lang[base] + rng.normal(0, T["sd_seed_item"], n_items))
        nbytes = np.maximum(1, np.round(content * r["byte_premium"] * byte_jitter[base])).astype(int)
        tokens = np.maximum(1, np.round(nbytes / (3.2 if tok == "bpe" else 1.0))).astype(int)
        tau = T["tau_base"] * tau_lang[base] * (T["tau_byte"] if tok == "byte" else 1.0) * tau_mult
        init = tokens * np.log2(4096 if tok == "bpe" else 256) * 1.05
        out = root / arm / lang / tok / f"seed{s}"
        out.mkdir(parents=True, exist_ok=True)
        train_tokens = int(tokens.sum() * 40)
        meta = dict(language=lang, tokenizer=tok, seed=s, backend="fake", params=n_params, total_steps=total_steps,
                    train_tokens=train_tokens, test_verses=n_items, fake=True)
        if lang.endswith("-cf-flexive"):
            meta["cf_lossless"] = {"flexive_lossless": True}  # the registered secondary (pre-registration PR 103)
        (out / "meta.json").write_text(json.dumps(meta))
        with (out / "curve.jsonl").open("w") as fh:
            for st in steps:
                f = st / total_steps
                bits = init if st == 0 else final * (1 + T["curve_A"] * np.exp(-f / tau))
                # dev books: same curve with mild late overfitting, so the dev-best checkpoint is near 80% of training
                rec = dict(step=st, epoch=f * 10, test_bits_total=float(bits.sum()),
                           dev_bits_total=float(bits.sum() * (1 + 0.05 * max(0.0, f - 0.8))),
                           test_bits_per_verse=float(bits.mean()), verse_bits=[round(float(b), 2) for b in bits])
                fh.write(json.dumps(rec) + "\n")
        with (out / "verse_bits.tsv").open("w") as fh:
            fh.write("verse_id\tbits\ttokens\tbytes\n")
            for vid, b, t, nb in zip(verse_ids, final, tokens, nbytes):
                fh.write(f"{vid}\t{round(float(b), 2):.2f}\t{t}\t{nb}\n")

    for lang in table["lang"]:
        for tok in tokenizers:
            for s in range(seeds):
                write_run("bible", lang, lang, tok, s, 0.0, 1.0, 2_000_000)
    if scale:
        for arm, (arm_langs, shift) in SCALE_ARMS.items():
            n_s = seeds_500mb if (arm == "un-500mb" and seeds_500mb) else seeds
            for lang in [l for l in arm_langs if l in present]:
                for s in range(n_s):
                    write_run(arm, lang, lang, "bpe", s, shift, 1.0, 10_000_000)
    if scale and counterfactual and "eng" in present:
        for arm in ("un-5mb", "un-50mb", "un-500mb"):
            for variant in ("eng-cf-identity", "eng-cf-sov", "eng-cf-consistent_head_final", "eng-cf-localshuffle"):
                d_final, tau_mult = UN_CF_EFFECTS.get(variant) or CF_EFFECTS[variant]
                for s in range(seeds_500mb if (arm == "un-500mb" and seeds_500mb) else seeds):
                    write_run(arm, variant, "eng", "bpe", s, SCALE_ARMS[arm][1] + d_final, tau_mult, 10_000_000)
    for barm, shift in NGRAM_SHIFT.items():
        for lang in table["lang"]:
            write_run(barm, lang, lang, "byte", 0, shift - T["byte_tokenizer"], 1.0, 1)
    translation_shift = {}
    if extra_translations:
        for lang in [l for l in XT_LANGS if l in present]:
            translation_shift[lang] = float(rng.normal(0, T["sd_translation"]))
            for s in range(seeds):
                write_run("bible-xt", f"{lang}__t2", lang, "bpe", s, translation_shift[lang], 1.0, 2_000_000)
    if counterfactual:
        for variant, (d_final, tau_mult) in CF_EFFECTS.items():
            base = variant.split("-cf-")[0]
            if base in present:
                # Turkish (H2b) runs under both tokenizers; other transforms under tokenizer A only.
                for tok in (tokenizers if base == "tur" else ("bpe",)):
                    for s in range(cf_seeds):
                        write_run("bible-cf", variant, base, tok, s, d_final, tau_mult, 2_000_000)
    # Written last so every quantity above keeps the value it had before these variants existed.
    if scale and counterfactual and "eng" in present:
        for arm in ("un-5mb", "un-50mb", "un-500mb"):
            for variant in UN_CF_LATE:
                if arm not in UN_CF_SIZES.get(variant, (arm,)):
                    continue
                d_final, tau_mult = UN_CF_EFFECTS[variant]
                for s in range(seeds_500mb if (arm == "un-500mb" and seeds_500mb) else seeds):
                    write_run(arm, variant, "eng", "bpe", s, SCALE_ARMS[arm][1] + d_final, tau_mult, 10_000_000)
    if counterfactual:
        for variant, (d_final, tau_mult) in CF_LATE_EFFECTS.items():
            base = variant.split("-cf-")[0]
            if base in present:
                for tok in (tokenizers if base == "tur" else ("bpe",)):
                    for s in range(cf_seeds):
                        write_run("bible-cf", variant, base, tok, s, d_final, tau_mult, 2_000_000)

    out = root.parent
    table.to_csv(out / "languages.csv", index=False)
    unit_table(table, content, verse_ids, rng).to_csv(out / "units.csv", index=False)
    vt[["verse_id", "proper_noun_density"]].to_csv(out / "verse_meta.csv", index=False)
    truth = dict(TRUTH, cf_effects={**CF_EFFECTS, **CF_LATE_EFFECTS}, un_cf_effects=UN_CF_EFFECTS, scale_arms={k: v[1] for k, v in SCALE_ARMS.items()}, n_items=n_items,
                 seeds=seeds, cf_seeds=cf_seeds, n_checkpoints=n_checkpoints, tokenizers=list(tokenizers), seed=seed,
                 u_family={k: float(v) for k, v in u_fam.items()}, translation_shift=translation_shift,
                 verse_effects=VERSE_EFFECTS)
    (out / "truth.json").write_text(json.dumps(truth, indent=2))
    return truth
