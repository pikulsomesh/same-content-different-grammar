#!/usr/bin/env python3
"""Put the brief's provisional section-6 values next to database evidence.

Reads the outputs of build_typology.py and writes data/brief_evidence.csv:
one row per language with, for each brief column, the database values that
bear on it (and where they came from). Judging agreement is left to
docs/discrepancies.md, which is written by hand from this file.

Usage: python typology/scripts/brief_evidence.py --data typology/data
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "config" / "languages.csv"
ORDERS = ["SVO", "SOV", "VSO", "VOS", "OVS", "OSV"]


def read(p, **kw):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, **kw))


def gb_order(g: dict) -> str:
    """Verb position from Grambank GB131/132/133 (+ GB136 fixed order)."""
    pos = [n for k, n in (("GB131", "V-initial"), ("GB132", "V-medial"), ("GB133", "V-final"))
           if g.get(k) == "1"]
    if not pos:
        return ""
    s = "/".join(pos)
    if g.get("GB136") == "0":
        s += " (order not fixed)"
    elif g.get("GB136") == "1":
        s += " (fixed)"
    return s


def uriel_order(u: dict) -> str:
    """Highest-scoring basic order in URIEL syntax_knn (imputed where WALS is missing)."""
    vals = {o: u.get(f"syntax_knn:S_{o}") for o in ORDERS}
    vals = {o: float(v) for o, v in vals.items() if v not in (None, "")}
    if not vals:
        return ""
    best = max(vals, key=vals.get)
    return f"{best} ({vals[best]:.2f})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    a = ap.parse_args()
    langs = read(CONFIG)
    w = defaultdict(dict)
    for r in read(a.data / "wals_values.csv"):
        w[r["lang"]][r["feature"]] = r["value_label"] + (f" [{r['wals_language']}]" if r["is_fallback"] == "true" else "")
    g = defaultdict(dict)
    for r in read(a.data / "grambank_values.csv"):
        g[r["lang"]][r["feature"]] = r["value"]
    u = {r["lang"]: r for r in read(a.data / "uriel_syntax.csv")}
    bp = {r["lang"]: r for r in read(a.data / "byte_premium.csv")}
    wide = {r["lang"]: r for r in read(a.data / "features_wide.csv")}

    out = []
    for lg in langs:
        L = lg["lang"]
        W, G = w[L], g[L]
        out.append({
            "lang": L, "name": lg["name"],
            "brief_family": lg["brief_family"], "glottolog_family": wide[L]["glottolog_family"],
            "brief_word_order": lg["brief_word_order"],
            "wals_81A": W.get("81A", ""), "wals_81B": W.get("81B", ""),
            "grambank_verb_position": gb_order(G),
            "uriel_knn_order": uriel_order(u[L]),
            "brief_morphology": lg["brief_morphology"],
            "wals_20A": W.get("20A", ""), "wals_21A": W.get("21A", ""),
            "wals_22A": W.get("22A", ""), "wals_26A": W.get("26A", ""),
            "wals_49A": W.get("49A", ""), "wals_98A": W.get("98A", ""),
            "gb_GB070_core_case": G.get("GB070", ""), "gb_GB409_ergative": G.get("GB409", ""),
            "brief_gender": lg["brief_gender"],
            "wals_30A": W.get("30A", ""), "wals_31A": W.get("31A", ""),
            "wals_32A": W.get("32A", ""), "wals_44A": W.get("44A", ""),
            "gb_GB051_sex": G.get("GB051", ""), "gb_GB053_animacy": G.get("GB053", ""),
            "gb_GB030_pron_gender": G.get("GB030", ""),
            "brief_script": lg["brief_script"],
            "arnett_writing_type": bp[L].get("writing_type_arnett", ""),
            "byte_premium": bp[L].get("byte_premium", ""),
            "wals_101A": W.get("101A", ""), "gb_GB522_prodrop": G.get("GB522", ""),
            "wals_45A": W.get("45A", ""), "gb_GB415_politeness": G.get("GB415", ""),
            "wals_77A": W.get("77A", ""),
            "n_wals_selected": wide[L]["n_wals_selected"],
            "n_grambank_selected": wide[L]["n_grambank_selected"],
        })
    with open(a.data / "brief_evidence.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(out[0].keys()), lineterminator="\n")
        wr.writeheader()
        wr.writerows(out)


if __name__ == "__main__":
    main()
