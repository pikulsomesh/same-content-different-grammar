"""Write model-ready tables and a spec for the registered R models (``confirmatory.R``)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


SESOI = 0.070  # 5% of verse bits on the log2 scale (prereg section 5)

# Blocks (prereg section 5, H3). Columns absent from the language table are skipped and listed.
BLOCKS = {
    "writing": ["log_bp", "script_type", "space_separated"],
    "syntax": ["word_order", "adposition_order", "relclause_order"],
    "morphology": ["morphology", "gender", "case"],
    "pragmatics": ["pro_drop", "politeness_pronouns", "evidentiality"],
}
CONTROLS = ["translation_style"]
# Arms whose text is generated, not translated (prereg section 2: confirmatory replication of H1-H4 if the gate
# triggers it). The translation-style control describes each language's Bible translation and has no counterpart in
# generated text (one generator, one prompt), so these arms fit the same models without it (DEVIATIONS 2026-12-22).
GENERATED_ARMS = ("synth",)


def is_generated_arm(arm: str) -> bool:
    return arm.startswith(GENERATED_ARMS)


def controls_for(arm: str) -> list[str]:
    return [] if is_generated_arm(arm) else list(CONTROLS)


def arm_label(arm: str) -> str:
    return "Synthetic arm" if is_generated_arm(arm) else ("Bible arm" if arm.startswith("bible") else f"{arm} arm")


# Registered writing-block sensitivity refits for H1-H3 (prereg section 6, PR 67; covariates PR 65): (a) the
# primary block plus log2 grapheme inventory; (b) a continuous block replacing script type.
WRITING_SENSITIVITY = {
    "plus_grapheme_inventory": ["log_bp", "script_type", "space_separated", "log2_grapheme_inventory"],
    "continuous_block": ["log_bp", "log2_grapheme_inventory", "space_separated"],
}

# Counterfactual transforms (prereg section 5, H4), named as in scdg.counterfactual.registry.VARIANTS, per base
# language. The registered confirmatory list is clause reorder (SVO, SOV, VSO), head-direction flip, add gender
# agreement (English), add case marking (case_pron) and lossless romanization of Hindi. The head-direction flip is one
# transform per base, adpositions and relative clauses together (validity conditions, linguist review): eng
# head_final, hin head_initial; its single-component variants (postpositions, relcl_pre, prepositions, relcl_post)
# are exploratory. The 70% parser-agreement rule (DEVIATIONS 2026-12-21, PR 87/91) moves Hindi SVO and VSO, English
# SOV + case_pron and consistent head-final English to exploratory.
CONFIRMATORY_TRANSFORMS = {("eng", "sov"), ("eng", "vso"), ("eng", "head_final"), ("hin", "head_initial"),
                           ("eng", "gender_add"), ("eng", "case_pron"), ("hin", "romanize")}
# Below the 70% parser-agreement threshold on changed UD dev sentences (results/counterfactual/ud_parser_check.md).
# Parser agreement on changed sentences below 70% (results/counterfactual/ud_parser_check.md as it stands at the tag;
# eng sov_case_pron is at 70.1%, so it and signed prediction 3 stay confirmatory; pre-registration PR 102).
PARSER_DEMOTED = {("hin", "svo"), ("hin", "vso"), ("eng", "consistent_head_final")}
HEAD_DIRECTION_COMPONENTS = {("eng", "postpositions"), ("eng", "relcl_pre"), ("hin", "prepositions"),
                             ("hin", "relcl_post")}
# "case" (plain case marking) is exploratory; the confirmatory case transform is "case_pron" (prereg PR 30).
LOSSY_TRANSFORMS = {"prodrop", "ipa", ("hin", "gender_remove")}
IDENTITY = "identity"
# H1b (prereg section 5; DEVIATIONS 2026-12-21, PR 91/94): verb-final English (xov) is the primary variant, S-O-V-X
# (sov) secondary. The local-shuffle positive control is a graded dose (share p of sentences shuffled); the
# parse-noise control bounds what parser errors alone could produce; consistent head-final English is secondary.
H1B_PRIMARY = "xov"
H1B_SECONDARY = ["sov"]
POSITIVE_CONTROL_DOSES = {"localshuffle_p10": 0.10, "localshuffle_p25": 0.25, "localshuffle": 1.0}
POSITIVE_CONTROL = "localshuffle"  # the p = 1.0 dose
H1B_DOSE_AT_LARGEST = "localshuffle_p25"  # sensitivity at 500 MB is inferred from 5 and 50 MB unless this dose runs there
PARSE_NOISE = "parsenoise"
H1B_SIZES_MB = [5, 50, 500]  # registered UN sizes; H1b is supported only if every one passes TOST
H1B_EXTRA = [H1B_PRIMARY, *H1B_SECONDARY, "consistent_head_final", *POSITIVE_CONTROL_DOSES, PARSE_NOISE]
# H2b (prereg PR 30): Turkish fusionalized vs Turkish identity, a separate claim from H4; tur-cf-flexive is its
# registered secondary variant (DEVIATIONS 2026-12-21, R1-2).
H2B = ("tur", "fusionalize")
H2B_SECONDARY = [("tur", "flexive")]
# H4 signed predictions (prereg PR 30), on English.
# The 2 x 2 uses the confirmatory case transform (case_pron, PR 39). consistent_head_final (case + head_final +
# sov, the RQ4 fixed variant in configs/rq4.yaml) must be trained in the Bible counterfactual arm for prediction 2 to run.
H4_SIGNED = dict(base="eng", sov="sov", harmonic="consistent_head_final", case="case_pron", sov_case="sov_case_pron")
# Predictions 2 and 3 use variants below the 70% parser-agreement threshold, so they are reported as exploratory
# (prereg section 5 H4, DEVIATIONS 2026-12-21); prediction 1 stays confirmatory.
H4_SIGNED_EXPLORATORY = ["harmonic_no_slower_than_sov"]
SPEED_SESOI_FRAC = 0.02
# baseline column -> arm suffix (results/<arm>-ngram-char/...). y_ngram_char (character KN 5-gram) is the registered
# refit; y_ngram (byte 5-gram) is reported but not script-neutral.
NGRAM_ARMS = {"y_ngram": "ngram", "y_ngram_char": "ngram-char"}

# Coding sensitivity refits (prereg section 7): each changes one coding alone; a flipped verdict is
# reported as coding-sensitive. value "own" for family means each listed language becomes its own family.
CODING_SENSITIVITY = [
    dict(name="creoles as their own family", langs=["hat", "tpi"], column="family", value="own"),
    dict(name="vocalized Syriac as alphabet", langs=["aii"], column="script_type", value="alphabet"),
    dict(name="Burmese case none", langs=["mya"], column="case", value="none"),
    dict(name="Igbo alignment nominative-accusative", langs=["ibo"], column="alignment", value="nominative-accusative"),
    dict(name="Assyrian Neo-Aramaic alignment nominative-accusative", langs=["aii"], column="alignment",
         value="nominative-accusative"),
]

ALT_COLUMNS = {"family": "family_alt", "script_type": "script_type_alt", "case": "case_alt",
               "morphology": "morphology_alt"}


def coding_sensitivity(languages: pd.DataFrame) -> list[dict]:
    """One refit per column whose linguist-review alternative differs for some language (``<col>_alt``).

    Falls back to the fixed list when the table has no alternative columns (older tables, fake data without them).
    """
    out = []
    for col, alt in ALT_COLUMNS.items():
        if col not in languages or alt not in languages:
            continue
        diff = languages[languages[alt].notna() & (languages[alt].astype(str) != languages[col].astype(str))]
        if diff.empty:
            continue
        out.append(dict(name=f"{col}: alternative coding ({', '.join(diff['lang'])})", langs=diff["lang"].tolist(),
                        column=col, value="per language", values=dict(zip(diff["lang"], diff[alt].astype(str)))))
    if not out:
        out = [c for c in CODING_SENSITIVITY if set(c["langs"]) & set(languages["lang"])]
    return out


# Languages left out of the confirmatory H1-H3 models (prereg section 2): Esperanto is constructed.
EXCLUDE_CONFIRMATORY = {"epo"}


def flexive_is_lossless(runs: pd.DataFrame) -> bool:
    """Pre-registration PR 103: tur-cf-flexive stays the H2b secondary only if every run's build recorded
    flexive_lossless = true (cf_stats.json, every split); otherwise, or when not recorded, it is exploratory."""
    if "flexive_lossless" not in runs:
        return False
    f = runs.loc[(runs["base"] == "tur") & (runs["variant"] == "flexive"), "flexive_lossless"]
    return len(f) > 0 and bool(f.map(lambda x: x is True or x == 1.0).all())


def transform_class(base: str, variant: str, flexive_lossless: bool = True) -> str:
    """H4 class of a counterfactual variant; only "confirmatory" enters the Holm family and the existence verdict."""
    if (base, variant) == H2B:
        return "H2b (separate registered claim)"
    if (base, variant) in H2B_SECONDARY:
        return "H2b secondary (registered)" if flexive_lossless else "exploratory (lossy: flexive build not injective)"
    if (base, variant) in CONFIRMATORY_TRANSFORMS:
        return "confirmatory"
    if (base, variant) == ("eng", "sov_case_pron"):
        return "2x2 cell for H4 signed prediction 3 (not a Holm member)"
    if (base, variant) in PARSER_DEMOTED:
        return "exploratory (parser agreement below 70%)"
    if variant in LOSSY_TRANSFORMS or (base, variant) in LOSSY_TRANSFORMS:
        return "exploratory (lossy)"
    if (base, variant) in HEAD_DIRECTION_COMPONENTS:
        return "exploratory (one component of the head-direction flip)"
    return "exploratory (not a registered single-feature transform)"


def _shared_items(d: pd.DataFrame) -> pd.DataFrame:
    n_runs = d.groupby(["lang", "seed"]).ngroups
    counts = d.groupby("item")[["lang", "seed"]].apply(lambda g: len(g.drop_duplicates()))
    return d[d["item"].isin(counts[counts == n_runs].index)]


def language_predictors(languages: pd.DataFrame) -> tuple[pd.DataFrame, dict, list[str]]:
    lt = languages.copy()
    if "byte_premium" in lt:
        lt["log_bp"] = np.log(lt["byte_premium"].astype(float))
    lt["word_order3"] = np.where(lt["word_order"].isin(["SOV", "SVO"]), lt["word_order"], "other")
    kinds, skipped = {}, []
    for cols in BLOCKS.values():
        for c in cols:
            if c not in lt or lt[c].isna().any() or lt[c].nunique() < 2:
                skipped.append(c)
            else:
                kinds[c] = "num" if pd.api.types.is_numeric_dtype(lt[c]) else "cat"
    for c in {c for cols in WRITING_SENSITIVITY.values() for c in cols} - set(kinds) - set(skipped):
        if c in lt and lt[c].notna().all() and lt[c].nunique() > 1:
            kinds[c] = "num" if pd.api.types.is_numeric_dtype(lt[c]) else "cat"
    for c in CONTROLS:
        if c in lt and lt[c].notna().all() and lt[c].nunique() > 1:
            kinds[c] = "cat"
        else:
            skipped.append(c)
    return lt, kinds, skipped


def export(res, languages: pd.DataFrame, out: Path, arm: str = "bible", n_boot: int = 2000, seed: int = 0) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    lt, kinds, skipped = language_predictors(languages)
    keep_cols = ["lang", "family", "word_order3", *[c for c in kinds if c not in ("family", "word_order3")]]
    if "name" in lt:
        keep_cols.append("name")
    if "flexivity" in lt:
        keep_cols.append("flexivity")
    if "naturalness_gap" in lt and lt["naturalness_gap"].notna().any():
        # exploratory naturalness adjustment: the gap, the Goldfish Bible-exposure indicator and their interaction
        lt["goldfish_exposure"] = lt.get("goldfish_bible_risk", pd.Series(False, index=lt.index)).fillna(False).astype(int)
        keep_cols += ["naturalness_gap", "goldfish_exposure"]
    lt = lt[list(dict.fromkeys(keep_cols))]
    files = {}

    items = res.items
    # Compression baselines (reviewer C1, prereg PR 30): per-verse log2 bits of character and byte 5-gram models
    # trained on the same books, merged so H1-H3 can be refit on neural minus baseline.
    baselines = {}
    for col, barm in NGRAM_ARMS.items():
        b = items[(items["arm"] == f"{arm}-{barm}") & items["variant"].isna()]
        if not b.empty:
            baselines[col] = (b.groupby(["lang", "item"], as_index=False)["log2_bits"].mean()
                              .rename(columns={"item": "verse", "log2_bits": col}))
    nat = items[(items["arm"] == arm) & items["variant"].isna() & ~items["lang"].isin(EXCLUDE_CONFIRMATORY)]
    for tok in sorted(nat["tokenizer"].unique()):
        d = _shared_items(nat[nat["tokenizer"] == tok])
        d = d[["lang", "seed", "item", "log2_bits", "log2_bits_devbest"]].rename(
            columns={"item": "verse", "log2_bits": "y", "log2_bits_devbest": "y_devbest"})
        if d["y_devbest"].isna().all():
            d = d.drop(columns="y_devbest")
        d = d.merge(lt, on="lang", how="inner")
        for col, b in baselines.items():
            d = d.merge(b, on=["lang", "verse"], how="left")
        d.insert(0, "tokenizer", tok)
        p = out / f"{arm}_{tok}_verses.csv"
        d.to_csv(p, index=False)
        files[f"verses_{tok}"] = p.name
        lang_level = d.groupby("lang", as_index=False)[["y", *[c for c in (*baselines, "y_devbest") if c in d]]] \
            .mean().merge(lt, on="lang")
        p = out / f"{arm}_{tok}_languages.csv"
        lang_level.to_csv(p, index=False)
        files[f"languages_{tok}"] = p.name

    cf = items[items["variant"].notna() & items["arm"].isin([arm, f"{arm}-cf"])]
    transforms = {}
    if not cf.empty:
        cf = cf[["tokenizer", "base", "variant", "seed", "item", "log2_bits", "auc_norm"]].rename(
            columns={"item": "verse", "log2_bits": "y", "auc_norm": "auc"})
        p = out / "counterfactual_verses.csv"
        cf.to_csv(p, index=False)
        files["cf_verses"] = p.name
        runs = res.counterfactual(arm)
        p = out / "counterfactual_runs.csv"
        runs[["tokenizer", "base", "variant", "seed", "mean_log2_bits", "auc_norm"]].to_csv(p, index=False)
        files["cf_runs"] = p.name
        flex_ok = flexive_is_lossless(runs)
        for b, v in cf[["base", "variant"]].drop_duplicates().itertuples(index=False):
            if v != IDENTITY:
                transforms[f"{b}/{v}"] = transform_class(b, v, flex_ok)

    # H1b (prereg section 5): verb-final English (primary) and S-O-V-X (secondary) vs identity in the UN scale arm,
    # per data size. Also consistent head-final (secondary), the graded local-shuffle positive control and the
    # parse-noise control.
    un = items[items["arm"].str.match(r"^un-\d+mb$") & items["variant"].isin([IDENTITY, *H1B_EXTRA])
               & (items["base"] == "eng") & (items["tokenizer"] == "bpe")]
    if not un.empty and IDENTITY in set(un["variant"]) and {H1B_PRIMARY, *H1B_SECONDARY} & set(un["variant"]):
        un = un.assign(size_mb=un["arm"].str.extract(r"^un-(\d+)mb$", expand=False).astype(int))
        un = un[["size_mb", "variant", "seed", "item", "log2_bits"]].rename(columns={"item": "document", "log2_bits": "y"})
        p = out / "un_counterfactual_documents.csv"
        un.to_csv(p, index=False)
        files["un_cf"] = p.name

    risk = languages.loc[languages.get("high_risk", pd.Series(False, index=languages.index)).fillna(False).astype(bool),
                         "lang"].tolist()
    spec = dict(
        baselines=sorted(baselines), sesoi=SESOI, speed_sesoi_frac=SPEED_SESOI_FRAC, positive_control=POSITIVE_CONTROL,
        h2b=dict(base=H2B[0], variant=H2B[1],
                 secondary=[v for b, v in H2B_SECONDARY if b == H2B[0] and transforms.get(f"{b}/{v}", "").startswith("H2b")]),
        h1b=dict(primary=H1B_PRIMARY, secondary=H1B_SECONDARY, sizes=H1B_SIZES_MB, doses=POSITIVE_CONTROL_DOSES,
                 dose_at_largest=H1B_DOSE_AT_LARGEST, parse_noise=PARSE_NOISE),
        h4_holm_family_size=len(CONFIRMATORY_TRANSFORMS), h4_signed=H4_SIGNED, h4_signed_exploratory=H4_SIGNED_EXPLORATORY, alpha=0.05, n_boot=n_boot, seed=seed, primary_tokenizer="bpe", control_tokenizer="byte",
        blocks={b: [c for c in cols if c in kinds] for b, cols in BLOCKS.items()},
        writing_sensitivity={k: cols for k, cols in WRITING_SENSITIVITY.items() if all(c in kinds for c in cols)},
        kinds=kinds, controls=[c for c in controls_for(arm) if c in kinds],
        arm=arm, arm_label=arm_label(arm), skipped_columns=sorted(set(skipped)),
        transforms=transforms, identity=IDENTITY, quality_risk_langs=risk, files=files,
        bp_from_bible_langs=languages.loc[languages.get("bp_from_bible", pd.Series(False, index=languages.index))
                                          .fillna(False).astype(bool), "lang"].tolist(),
        goldfish_bible_langs=languages.loc[languages.get("goldfish_bible_risk", pd.Series(False, index=languages.index))
                                           .fillna(False).astype(bool), "lang"].tolist(),
        pre1950_langs=languages.loc[languages.get("pre1950", pd.Series(False, index=languages.index))
                                    .fillna(False).astype(bool), "lang"].tolist(),
        morph_low_confidence_langs=languages.loc[languages.get("morph_low_confidence", pd.Series(False, index=languages.index))
                                                 .fillna(False).astype(bool), "lang"].tolist(),
        coding_sensitivity=coding_sensitivity(languages[~languages["lang"].isin(EXCLUDE_CONFIRMATORY)]),
        excluded_from_confirmatory=sorted(EXCLUDE_CONFIRMATORY & set(languages["lang"])),
    )
    (out / "spec.json").write_text(json.dumps(spec, indent=2))
    return spec
