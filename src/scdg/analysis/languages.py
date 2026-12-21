"""Build the analysis language table from the repository's typology and Bible selection tables.

Sources (all committed):

- ``typology/data/features_coded.csv``  one coded value per language (word order, gender, case,
  pro-drop, script type, byte premium, Glottolog family). The table to use for analysis.
- ``typology/data/features_wide.csv``   WALS 85A, 90A, 45A, 77A for the syntax and pragmatics blocks.
- ``typology/config/languages.csv``     the brief's provisional morphology (only until morphological
  type is coded from WALS 20A/21A/22A/26A as the pre-registration requires; flagged in the report).
- ``data/bible/selection.csv``          translation style (a control) and high-risk editions
  (robustness check 4).

Coarsening, applied so that every language keeps a value and every H3 model has the same 50 rows:
gender and case become present / none (6-7 languages have "present, count not coded"); every
feature that a source leaves empty gets the level ``not coded``. These are analysis choices made
here, not registered ones; the report lists them so they can be fixed before the prereg-v1 tag.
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


def _presence(v) -> str:
    v = _clean(v)
    if pd.isna(v):
        return NOT_CODED
    return "none" if v in ("none", "No case") else "present"


def _morphology(brief: str) -> str:
    if pd.isna(brief):
        return NOT_CODED
    b = brief.lower()
    for key, val in (("polysynthetic", "other"), ("root-and-pattern", "root-and-pattern"), ("agglutinative", "agglutinative"),
                     ("fusional", "fusional"), ("isolating", "isolating"), ("analytic", "isolating")):
        if key in b:
            return val
    return NOT_CODED


def _map(v, table: dict, default=NOT_CODED):
    v = _clean(v)
    return default if pd.isna(v) else table.get(v, "other")


def build(repo: str | Path = ".", byte_premium: str = "published") -> pd.DataFrame:
    """``byte_premium``: ``published`` (Arnett et al. 2024, via the typology table) or ``corpus`` (computed on
    our own aligned NT verses, ``data/bible/covariates.csv``; Burmese is inflated by zero-width spaces)."""
    repo = Path(repo)
    coded = pd.read_csv(repo / "typology/data/features_coded.csv")
    wide = pd.read_csv(repo / "typology/data/features_wide.csv").set_index("lang")
    conf = pd.read_csv(repo / "typology/config/languages.csv").set_index("lang")
    sel = pd.read_csv(repo / "data/bible/selection.csv").set_index("lang")

    out = pd.DataFrame({"lang": coded["lang"], "name": coded["name"], "family": coded["glottolog_family"]})
    out["word_order"] = coded["word_order"].map(lambda v: _map(v, WORD_ORDER))
    out["script_type"] = coded["script_type"].map(lambda v: _map(v, SCRIPT))
    out["byte_premium"] = coded["byte_premium"].astype(float)
    out["byte_premium_source"] = "published (Arnett et al. 2024)"
    if byte_premium == "corpus":
        cov = pd.read_csv(repo / "data/bible/covariates.csv").set_index("lang")["byte_premium"]
        out["byte_premium"] = out["lang"].map(cov).astype(float)
        out["byte_premium_source"] = "corpus (data/bible/covariates.csv)"
        if out["byte_premium"].isna().any():
            raise ValueError(f"no corpus byte premium for {sorted(out.loc[out['byte_premium'].isna(), 'lang'])}")
    elif byte_premium != "published":
        raise ValueError("byte_premium must be 'published' or 'corpus'")
    out["gender"] = coded["gender"].map(_presence)
    out["case"] = coded["case"].map(_presence)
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
    out["morphology"] = L.map(lambda l: _morphology(conf["brief_morphology"].get(l)))
    out["morphology_source"] = "brief section 6 (provisional, not the registered WALS coding)"
    style = sel["style"].replace({"meaning-based": "meaning"})
    out["translation_style"] = L.map(style).fillna(NOT_CODED)
    out["high_risk"] = L.map(sel["status"].eq("high-risk")).fillna(False).astype(bool)
    missing = sorted(set(L) - set(sel.index))
    if missing:
        raise ValueError(f"languages in the typology table but not in data/bible/selection.csv: {missing}")
    return out


def coverage(table: pd.DataFrame) -> dict:
    """Languages with ``not coded`` per feature (for the report)."""
    return {c: sorted(table.loc[table[c].astype(str) == NOT_CODED, "lang"]) for c in table.columns
            if (table[c].astype(str) == NOT_CODED).any()}
