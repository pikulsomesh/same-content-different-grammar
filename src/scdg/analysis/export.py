"""Write model-ready tables and a spec for the registered R models (``confirmatory.R``)."""

from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd


SESOI = 0.070  # 5% of verse bits on the log2 scale (prereg section 5)

# Blocks (prereg section 5, H3). Columns absent from the language table are skipped and listed.
BLOCKS = {
    "writing": ["log_bp", "script_type"],
    "syntax": ["word_order", "adposition_order", "relclause_order"],
    "morphology": ["morphology", "gender", "case"],
    "pragmatics": ["pro_drop", "politeness_pronouns", "evidentiality"],
}
CONTROLS = ["translation_style"]

# Counterfactual transforms (prereg section 5, H4), named as in scdg.counterfactual.registry.VARIANTS.
# Information-preserving single-feature transforms are confirmatory; lossy ones exploratory; anything
# else (e.g. the sov_case / vso_case cells of the 2 x 2 design) is exploratory.
CONFIRMATORY_TRANSFORMS = {"svo", "sov", "vso", "postpositions", "prepositions", "relcl_pre", "relcl_post",
                           "head_final", "head_initial", "case_pron", "romanize", ("eng", "gender_add")}
# "case" (plain case marking) is exploratory; the confirmatory case transform is "case_pron" (prereg PR 30).
LOSSY_TRANSFORMS = {"prodrop", "ipa", ("hin", "gender_remove")}
IDENTITY = "identity"
# UN English variants beside identity: sov (H1b), consistent_head_final (secondary), localshuffle (positive control).
H1B_EXTRA = ["sov", "consistent_head_final", "localshuffle"]
POSITIVE_CONTROL = "localshuffle"
# H2b (prereg PR 30): Turkish fusionalized vs Turkish identity, a separate claim from H4.
H2B = ("tur", "fusionalize")
# H4 signed predictions (prereg PR 30), on English. Prediction 3 (2 x 2 word order x case) uses the confirmatory
# case transform case_pron and its cell sov_case_pron (DEVIATIONS 2026-12-21, H4); plain case / sov_case are exploratory.
H4_SIGNED = dict(base="eng", sov="sov", harmonic="consistent_head_final", case="case_pron", sov_case="sov_case_pron")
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


def transform_class(base: str, variant: str) -> str:
    if (base, variant) == H2B:
        return "H2b (separate registered claim)"
    if variant in CONFIRMATORY_TRANSFORMS or (base, variant) in CONFIRMATORY_TRANSFORMS:
        return "confirmatory"
    if variant in LOSSY_TRANSFORMS or (base, variant) in LOSSY_TRANSFORMS:
        return "exploratory (lossy)"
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
    # A registered predictor with a missing value would otherwise be dropped from every model without notice;
    # missing codings must be explicit ("not coded" level, prereg section 7). Absent columns are skipped and listed.
    used = lt[~lt["lang"].isin(EXCLUDE_CONFIRMATORY)]
    missing = {c: used.loc[used[c].isna(), "lang"].tolist()
               for c in [*(c for cols in BLOCKS.values() for c in cols), *CONTROLS] if c in used and used[c].isna().any()}
    if missing:
        raise ValueError("registered predictors have missing values (code them, e.g. as 'not coded', instead of "
                         "dropping the predictor): " + "; ".join(
                             f"{c}{' (from byte_premium)' if c == 'log_bp' else ''}: {', '.join(map(str, l))}"
                             for c, l in missing.items()))
    for cols in BLOCKS.values():
        for c in cols:
            if c not in lt or lt[c].nunique() < 2:
                skipped.append(c)
            else:
                kinds[c] = "num" if pd.api.types.is_numeric_dtype(lt[c]) else "cat"
    for c in CONTROLS:
        if c in lt and lt[c].nunique() > 1:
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
        dropped = sorted(set(d["lang"]) - set(lt["lang"]))
        if dropped:
            warnings.warn(f"{arm}/{tok}: languages with results but no row in the language table are left out of the "
                          f"model tables: {', '.join(dropped)}", stacklevel=2)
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
        for b, v in cf[["base", "variant"]].drop_duplicates().itertuples(index=False):
            if v != IDENTITY:
                transforms[f"{b}/{v}"] = transform_class(b, v)

    # H1b (prereg section 5): English SOV relinearization vs identity in the UN scale arm, per data size.
    # Also the consistent head-final stack (secondary) and the local-shuffle positive control.
    un = items[items["arm"].str.match(r"^un-\d+mb$") & items["variant"].isin([IDENTITY, *H1B_EXTRA])
               & (items["base"] == "eng") & (items["tokenizer"] == "bpe")]
    if not un.empty and {IDENTITY, "sov"} <= set(un["variant"]):
        un = un.assign(size_mb=un["arm"].str.extract(r"^un-(\d+)mb$", expand=False).astype(int))
        un = un[["size_mb", "variant", "seed", "item", "log2_bits"]].rename(columns={"item": "document", "log2_bits": "y"})
        p = out / "un_counterfactual_documents.csv"
        un.to_csv(p, index=False)
        files["un_cf"] = p.name

    risk = languages.loc[languages.get("high_risk", pd.Series(False, index=languages.index)).fillna(False).astype(bool),
                         "lang"].tolist()
    spec = dict(
        baselines=sorted(baselines), sesoi=SESOI, speed_sesoi_frac=SPEED_SESOI_FRAC, positive_control=POSITIVE_CONTROL,
        h2b=dict(base=H2B[0], variant=H2B[1]), h4_signed=H4_SIGNED, alpha=0.05, n_boot=n_boot, seed=seed, primary_tokenizer="bpe", control_tokenizer="byte",
        blocks={b: [c for c in cols if c in kinds] for b, cols in BLOCKS.items()},
        kinds=kinds, controls=[c for c in CONTROLS if c in kinds], skipped_columns=sorted(set(skipped)),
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
