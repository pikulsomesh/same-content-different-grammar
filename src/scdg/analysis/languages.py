"""Build the analysis language table from the repository's typology and Bible selection tables.

Sources (all committed):

- ``typology/data/features_coded.csv``  one coded value per language (word order, gender, case,
  pro-drop, script type, byte premium, Glottolog family). The table to use for analysis.
- ``typology/data/features_wide.csv``   WALS 85A, 90A, 45A, 77A for the syntax and pragmatics blocks.
- ``data/bible/selection.csv``          translation style (a control) and high-risk editions
  (robustness check 4).

Registered coding (prereg PR 30): H2 uses ``morph_type_prereg``; H3 uses ``gender_present`` and
``case_present``. A feature a source leaves empty gets the level ``not coded`` so every H3 model keeps
all languages; the registered sensitivity analysis drops those languages. ``morph_type_confidence``
marks the low-confidence morphology codings dropped in robustness check 5.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

NOT_CODED = "not coded"

WORD_ORDER = {"SOV": "SOV", "SVO": "SVO", "VSO": "VSO", "VOS": "VOS", "verb-initial": "verb-initial",
              "no dominant order": "no-dominant"}
SCRIPT = {"alphabet": "alphabet", "abugida": "abugida", "abjad": "abjad", "logographic": "logographic",
          "mixed": "mixed"}


def _clean(v):
    if pd.isna(v):
        return np.nan
    return str(v).rstrip("*").strip()


def _map(v, table: dict, default=NOT_CODED):
    v = _clean(v)
    return default if pd.isna(v) else table.get(v, "other")


def build(repo: str | Path = ".", byte_premium: str = "published") -> pd.DataFrame:
    """``byte_premium``: ``published`` (Arnett et al. 2024, via the typology table) or ``corpus`` (computed on
    our own aligned NT verses, ``data/bible/covariates.csv``; Burmese is inflated by zero-width spaces)."""
    repo = Path(repo)
    coded = pd.read_csv(repo / "typology/data/features_coded.csv")
    wide = pd.read_csv(repo / "typology/data/features_wide.csv").set_index("lang")
    sel = pd.read_csv(repo / "data/bible/selection.csv").set_index("lang")

    out = pd.DataFrame({"lang": coded["lang"], "name": coded["name"], "family": coded["glottolog_family"]})
    out["word_order"] = coded["word_order"].map(lambda v: _map(v, WORD_ORDER))
    out["script_type"] = coded["script_type"].map(lambda v: _map(v, SCRIPT))
    out["byte_premium"] = coded["byte_premium"].astype(float)
    out["byte_premium_source"] = "published (Arnett et al. 2024)"
    # Byte premiums Arnett et al. computed from the Bible itself are partly circular as an H3 predictor
    # (paper review C1); H3 is rerun without them.
    out["bp_from_bible"] = coded["byte_premium_source"].eq("bible")
    if byte_premium == "corpus":
        cov = pd.read_csv(repo / "data/bible/covariates.csv").set_index("lang")["byte_premium"]
        out["byte_premium"] = out["lang"].map(cov).astype(float)
        out["byte_premium_source"] = "corpus (data/bible/covariates.csv)"
        if out["byte_premium"].isna().any():
            raise ValueError(f"no corpus byte premium for {sorted(out.loc[out['byte_premium'].isna(), 'lang'])}")
    elif byte_premium != "published":
        raise ValueError("byte_premium must be 'published' or 'corpus'")
    yes_no = {"yes": "present", "no": "none"}
    out["gender"] = coded["gender_present"].map(lambda v: _map(v, yes_no))
    out["case"] = coded["case_present"].map(lambda v: _map(v, yes_no))
    out["pro_drop"] = coded["pro_drop"].map(lambda v: NOT_CODED if pd.isna(v) else str(v))
    out["alignment"] = coded["alignment"].fillna(NOT_CODED)
    L = out["lang"]
    out["adposition_order"] = L.map(lambda l: _map(wide["wals_85A"].get(l), {
        "Prepositions": "prepositions", "Postpositions": "postpositions"}))
    out["relclause_order"] = L.map(lambda l: _map(wide["wals_90A"].get(l), {
        "Noun-Relative clause": "postnominal", "Relative clause-Noun": "prenominal"}))
    out["politeness_pronouns"] = L.map(lambda l: _map(wide["wals_45A"].get(l), {
        "No politeness distinction": "none"}, ) if not pd.isna(wide["wals_45A"].get(l)) else NOT_CODED)
    out.loc[~out["politeness_pronouns"].isin(["none", NOT_CODED]), "politeness_pronouns"] = "present"
    out["evidentiality"] = L.map(lambda l: _map(wide["wals_77A"].get(l), {"No grammatical evidentials": "none"}))
    out.loc[~out["evidentiality"].isin(["none", NOT_CODED]), "evidentiality"] = "present"
    out["morphology"] = coded["morph_type_prereg"].fillna(NOT_CODED)
    out["morphology_source"] = "typology codebook (features_coded.csv: morph_type_prereg)"
    out["morph_low_confidence"] = coded["morph_type_confidence"].eq("low")
    style = sel["style"].replace({"meaning-based": "meaning"})
    out["translation_style"] = L.map(style).fillna(NOT_CODED)
    out["high_risk"] = L.map(sel["status"].eq("high-risk")).fillna(False).astype(bool)
    # Edition age robustness (prereg PR 30): H1-H3 refit without editions published before 1950.
    # Unknown years stay in the refit and are listed in the report.
    out["edition_year"] = L.map(pd.to_numeric(sel["year"], errors="coerce"))
    out["pre1950"] = out["edition_year"].lt(1950)
    # Alternative codings from the linguist reviews (features_coded.csv *_alt columns, PR 38): the registered
    # coding-sensitivity refits swap each column to its alternative (prereg section 7).
    if "family_alt" in coded:
        out["family_alt"] = coded["family_alt"].where(coded["family_alt"].notna(), out["family"])
    if "script_type_alt" in coded:
        out["script_type_alt"] = coded["script_type_alt"].map(lambda v: _map(v, SCRIPT)).where(
            coded["script_type_alt"].notna(), out["script_type"])
    if "case_present_alt" in coded:
        out["case_alt"] = coded["case_present_alt"].map(lambda v: _map(v, yes_no)).where(
            coded["case_present_alt"].notna(), out["case"])
    if "morph_type_prereg_alt" in coded:
        out["morphology_alt"] = coded["morph_type_prereg_alt"].where(coded["morph_type_prereg_alt"].notna(),
                                                                     out["morphology"])
    # Writing-system covariates measured on the processed Bible text (typology/data/writing_system.csv, PR 65):
    # space separation is in the primary writing block; log2 grapheme inventory enters the registered refits.
    ws = repo / "typology/data/writing_system.csv"
    if ws.exists():
        w = pd.read_csv(ws).set_index("lang")
        out["space_separated"] = L.map(w["space_separated"]).astype("Int64")
        out["log2_grapheme_inventory"] = L.map(w["log2_grapheme_inventory"]).astype(float)
    # H2 continuous secondary (prereg PR 30): Grambank flexivity, only where at least 10 features are coded.
    if "grambank_flexivity" in coded:
        out["flexivity"] = coded["grambank_flexivity"].where(coded["grambank_flexivity_n"].fillna(0) >= 10)
    # Goldfish naturalness covariate: languages whose Goldfish training data may include Bible text
    # (configs/goldfish_models.csv, bible_in_training != "no"); exploratory leave-out refit.
    gf = repo / "configs/goldfish_models.csv"
    if gf.exists():
        g = pd.read_csv(gf).set_index("lang")["bible_in_training"].astype(str).str.strip()
        out["goldfish_bible_risk"] = L.map(g).fillna("no").ne("no")
    # Naturalness covariate (exploratory, not a registered control): Goldfish bits per byte on Bible text minus
    # the same model on length-matched FineWeb-2 web text (results/naturalness/bible/naturalness.csv).
    nat = repo / "results/naturalness/bible/naturalness.csv"
    if nat.exists():
        out["naturalness_gap"] = L.map(pd.read_csv(nat).set_index("lang")["gap_bpb"])
    missing = sorted(set(L) - set(sel.index))
    if missing:
        raise ValueError(f"languages in the typology table but not in data/bible/selection.csv: {missing}")
    return out


def coverage(table: pd.DataFrame) -> dict:
    """Languages with ``not coded`` per feature (for the report)."""
    return {c: sorted(table.loc[table[c].astype(str) == NOT_CODED, "lang"]) for c in table.columns
            if (table[c].astype(str) == NOT_CODED).any()}
