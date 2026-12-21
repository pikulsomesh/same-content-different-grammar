#!/usr/bin/env python3
"""Collapse the database values into one coded value per language and variable.

Each value carries the source it came from. Precedence:
  1. config/overrides.csv (documented project decisions and hand coding)
  2. WALS
  3. Grambank
Variables left empty have no database value and no hand coding yet.
The rules are documented in typology/docs/coding_rules.md.

Usage: python typology/scripts/code_features.py --data typology/data
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "config"
VARS = ["word_order", "gender", "case", "alignment", "pro_drop", "script_type"]

WALS_ORDER = {"SOV": "SOV", "SVO": "SVO", "VSO": "VSO", "VOS": "VOS", "OVS": "OVS",
              "OSV": "OSV", "No dominant order": "no dominant order"}
WALS_GENDER = {"None": "none", "Two": "2", "Three": "3", "Four": "4", "Five or more": "5+"}
WALS_ALIGN = {"Neutral": "neutral",
              "Nominative - accusative (standard)": "nominative-accusative",
              "Nominative - accusative (marked nominative)": "nominative-accusative",
              "Ergative - absolutive": "ergative", "Tripartite": "tripartite",
              "Active-inactive": "active"}


PREREG_TYPE = {"agglutinative": "agglutinative", "fusional": "fusional", "isolating": "isolating",
               "root-and-pattern": "root-and-pattern"}  # polysynthetic -> other


def presence(v: str) -> str:
    if not v:
        return ""
    return "no" if v == "none" else "yes"


def morph_conflict(t: str, row: dict) -> str:
    """Flag where WALS inflectional data point away from the hand-coded type."""
    out = []
    if row["wals_20A"] in ("Exclusively isolating", "Tonal/isolating") and t != "isolating":
        out.append("20A isolating")
    if row["wals_20A"] == "Exclusively concatenative" and t == "isolating":
        out.append("20A concatenative")
    if row["wals_22A"] == "0-1 category per word" and t in ("agglutinative", "polysynthetic"):
        out.append("22A low synthesis")
    if row["wals_22A"] in ("6-7 categories per word", "8-9 categories per word",
                           "10-11 categories per word", "12-13 categories per word") and t == "isolating":
        out.append("22A high synthesis")
    if row["wals_21A"] == "Case + number" and t == "agglutinative":
        out.append("21A cumulative case+number")
    if row["wals_26A"] == "Little affixation" and t in ("agglutinative", "polysynthetic"):
        out.append("26A little affixation")
    return "; ".join(out)


def read(p, **kw):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, **kw))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    a = ap.parse_args()
    langs = read(CONFIG / "languages.csv")
    ov = {(r["lang"], r["variable"]): r for r in read(CONFIG / "overrides.csv")}
    w, g = defaultdict(dict), defaultdict(dict)
    for r in read(a.data / "wals_values.csv"):
        w[r["lang"]][r["feature"]] = r
    for r in read(a.data / "grambank_values.csv"):
        g[r["lang"]][r["feature"]] = r["value"]
    bp = {r["lang"]: r for r in read(a.data / "byte_premium.csv")}
    fam = {r["lang"]: r["glottolog_family"] for r in read(a.data / "features_wide.csv")}
    mt = {r["lang"]: r for r in read(CONFIG / "morph_type.csv")}
    sens = {(r["lang"], r["variable"]): r for r in read(CONFIG / "sensitivity.csv")}
    gi = {r["lang"]: r for r in read(a.data / "grambank_indices.csv")}

    def wv(L, f):
        r = w[L].get(f)
        if not r:
            return None, None
        tag = f"WALS {f}" + (f" ({r['wals_language']})" if r["is_fallback"] == "true" else "")
        return r["value_label"], tag

    out = []
    for lg in langs:
        L, G = lg["lang"], g[lg["lang"]]
        row = {"lang": L, "name": lg["name"], "glottolog_family": fam[L],
               }
        coded = {}
        # word order
        v, s = wv(L, "81A")
        if v in WALS_ORDER:
            coded["word_order"] = (WALS_ORDER[v], s)
        else:
            pos = [n for k, n in (("GB131", "verb-initial"), ("GB132", "SVO"), ("GB133", "SOV"))
                   if G.get(k) == "1"]
            if len(pos) == 1:
                coded["word_order"] = (pos[0], "Grambank GB131-133")
        # gender: agreement-based (Grambank sex/animacy-based class system), count from WALS 30A
        v, s = wv(L, "30A")
        has_gb = G.get("GB051") in ("0", "1") or G.get("GB053") in ("0", "1")
        gb_gender = G.get("GB051") == "1" or G.get("GB053") == "1"
        if v in WALS_GENDER and (not has_gb or gb_gender or v == "None"):
            coded["gender"] = (WALS_GENDER[v], s)
        elif has_gb:
            coded["gender"] = ("present, count not coded" if gb_gender else "none", "Grambank GB051/GB053")
        # case
        v, s = wv(L, "49A")
        if v:
            coded["case"] = ("none" if v.startswith("No ") else v, s)
        elif G.get("GB070") in ("0", "1"):
            coded["case"] = ("none" if G["GB070"] == "0" else "present, count not coded", "Grambank GB070")
        # alignment of case marking
        v, s = wv(L, "98A")
        if v in WALS_ALIGN:
            coded["alignment"] = (WALS_ALIGN[v], s)
        elif G.get("GB409") == "1":
            coded["alignment"] = ("ergative (at least partly)", "Grambank GB409")
        elif G.get("GB070") == "0" and G.get("GB409") == "0":
            coded["alignment"] = ("neutral", "Grambank GB070/GB409")
        elif G.get("GB409") == "0":
            coded["alignment"] = ("non-ergative", "Grambank GB409")
        # pro-drop: Grambank GB522 first (direct question), else WALS 101A
        if G.get("GB522") in ("0", "1"):
            coded["pro_drop"] = ("yes" if G["GB522"] == "1" else "no", "Grambank GB522")
        else:
            v, s = wv(L, "101A")
            if v:
                coded["pro_drop"] = ("no" if v.startswith("Obligatory") else "yes", s)
        # script type
        if bp[L].get("writing_type_arnett"):
            coded["script_type"] = (bp[L]["writing_type_arnett"].replace("logography", "logographic"),
                                    "Arnett et al. 2024")
        for var in VARS:
            if (L, var) in ov:
                coded[var] = (ov[(L, var)]["value"], ov[(L, var)]["source"])
            val, src = coded.get(var, ("", ""))
            row[var], row[f"{var}_source"] = val, src
        # presence flags (pre-registration uses gender and case as present/absent)
        row["gender_present"] = presence(row["gender"])
        row["case_present"] = presence(row["case"])
        # morphological type: hand-coded traditional classification, checked against WALS
        m = mt[L]
        row["morph_type"] = m["morph_type"]
        row["morph_type_prereg"] = PREREG_TYPE.get(m["morph_type"], "other")
        row["morph_type_confidence"] = m["confidence"]
        row["morph_type_source"] = "hand: config/morph_type.csv"
        for f in ("20A", "21A", "22A", "26A"):
            row[f"wals_{f}"] = (wv(L, f)[0] or "")
        row["morph_type_wals_conflict"] = morph_conflict(m["morph_type"], row)
        row["morph_type_note"] = m["note"]
        # continuous Grambank scores (see build_typology.grambank_indices)
        for k in ("grambank_fusion", "grambank_fusion_n", "grambank_flexivity", "grambank_flexivity_n"):
            row[k] = gi[L][k]
        # reviewer-split items: primary value above, alternative for sensitivity analyses
        for var in ("alignment", "script_type", "case", "morph_type"):
            s_ = sens.get((L, var))
            if s_ and s_["primary"] != row[var]:
                raise SystemExit(f"sensitivity.csv primary for {L}/{var} is {s_['primary']!r}, coded {row[var]!r}")
            row[f"{var}_alt"] = s_["alternative"] if s_ else row[var]
        row["case_present_alt"] = presence(row["case_alt"])
        row["morph_type_prereg_alt"] = PREREG_TYPE.get(row["morph_type_alt"], "other")
        s_ = sens.get((L, "family"))
        row["family_alt"] = s_["alternative"] if s_ else row["glottolog_family"]
        row["byte_premium"] = bp[L].get("byte_premium", "")
        row["byte_premium_source"] = bp[L].get("bp_source", "")
        out.append(row)
    with open(a.data / "features_coded.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(out[0].keys()), lineterminator="\n")
        wr.writeheader()
        wr.writerows(out)


if __name__ == "__main__":
    main()
