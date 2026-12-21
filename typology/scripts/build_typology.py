#!/usr/bin/env python3
"""Build the typological feature table for the 50-language sample.

Sources (all pinned by commit in typology/SOURCES.md):
  * WALS Online CLDF      https://github.com/cldf-datasets/wals
  * Grambank CLDF         https://github.com/grambank/grambank
  * Glottolog CLDF        https://github.com/glottolog/glottolog-cldf  (family check)
  * Byte premium table    https://github.com/catherinearnett/byte-premium-tool
  * URIEL via lang2vec    https://pypi.org/project/lang2vec/

Usage:
  python typology/scripts/build_typology.py --data DIR --out typology/data
where DIR contains clones named wals/, grambank/, glottolog/ and bp/
(see typology/scripts/fetch_sources.sh).
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parent / "config" / "languages.csv"

# WALS features coded per brief section 5, plus supplementary word-order and
# morphology chapters used by Arzt et al. style analyses.
WALS_FEATURES = {
    # layer 1: syntax
    "81A": "syntax", "81B": "syntax", "82A": "syntax", "83A": "syntax",
    "85A": "syntax", "86A": "syntax", "87A": "syntax", "88A": "syntax",
    "89A": "syntax", "90A": "syntax", "143A": "syntax",
    # layer 2: morphology
    "20A": "morphology", "21A": "morphology", "22A": "morphology",
    "26A": "morphology", "30A": "morphology", "31A": "morphology",
    "32A": "morphology", "44A": "morphology", "49A": "morphology",
    "51A": "morphology", "98A": "morphology", "100A": "morphology",
    "37A": "morphology", "38A": "morphology",
    # layer 4: pragmatics
    "101A": "pragmatics", "45A": "pragmatics", "77A": "pragmatics",
    "78A": "pragmatics",
}

GRAMBANK_FEATURES = {
    # word order
    "GB130": "syntax", "GB131": "syntax", "GB132": "syntax", "GB133": "syntax",
    "GB136": "syntax", "GB134": "syntax",
    # gender / noun class
    "GB051": "morphology", "GB052": "morphology", "GB053": "morphology",
    "GB030": "morphology", "GB170": "morphology", "GB171": "morphology",
    "GB321": "morphology",
    # case / alignment
    "GB070": "morphology", "GB071": "morphology", "GB072": "morphology",
    "GB409": "morphology",
    # verbal affixation
    "GB079": "morphology", "GB080": "morphology",
    # pragmatics
    "GB522": "pragmatics", "GB415": "pragmatics",
}

URIEL_SETS = ["syntax_wals", "syntax_knn"]
URIEL_ISO = {"ory": "ori"}  # lang2vec only knows the Odia macrolanguage code


def read_csv(path: Path, **kw):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, **kw))


def write_csv(path: Path, rows: list[dict], fields: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def wals_long(data: Path, langs: list[dict]) -> list[dict]:
    params = {r["ID"]: r for r in read_csv(data / "wals/cldf/parameters.csv")}
    codes = {r["ID"]: r for r in read_csv(data / "wals/cldf/codes.csv")}
    values = defaultdict(dict)
    for r in read_csv(data / "wals/cldf/values.csv"):
        if r["Parameter_ID"] in WALS_FEATURES:
            values[r["Language_ID"]][r["Parameter_ID"]] = r
    out = []
    for lg in langs:
        for fid, layer in WALS_FEATURES.items():
            src_code, v = lg["wals_code"], values.get(lg["wals_code"], {}).get(fid)
            if v is None and lg["wals_fallback"]:
                src_code, v = lg["wals_fallback"], values[lg["wals_fallback"]].get(fid)
            if v is None:
                continue
            code = codes.get(v["Code_ID"], {})
            out.append({
                "lang": lg["lang"], "layer": layer, "feature": fid,
                "chapter": params[fid]["Chapter_ID"],
                "feature_name": params[fid]["Name"],
                "value": v["Value"], "value_label": code.get("Name", ""),
                "wals_language": src_code,
                "is_fallback": str(src_code != lg["wals_code"]).lower(),
                "source": v["Source"],
            })
    return out


def grambank_long(data: Path, langs: list[dict]) -> list[dict]:
    glotto_parent = {r["ID"]: r["Language_ID"] for r in read_csv(data / "glottolog/cldf/languages.csv")
                     if r["Level"] == "dialect" and r["Language_ID"]}
    params = {r["ID"]: r for r in read_csv(data / "grambank/cldf/parameters.csv")}
    codes = {r["ID"]: r for r in read_csv(data / "grambank/cldf/codes.csv")}
    gl = {r["ID"]: r for r in read_csv(data / "grambank/cldf/languages.csv")}
    values = defaultdict(dict)
    for r in read_csv(data / "grambank/cldf/values.csv"):
        if r["Parameter_ID"] in GRAMBANK_FEATURES:
            values[r["Language_ID"]][r["Parameter_ID"]] = r
    out = []
    for lg in langs:
        gid = lg.get("grambank_glottocode") or lg["glottocode"]
        if gid not in gl:
            # dialect-level glottocode (e.g. Standard Indonesian): use parent language
            gid = glotto_parent.get(gid, gid)
        if gid not in gl:
            continue
        for fid, layer in GRAMBANK_FEATURES.items():
            v = values[gid].get(fid)
            if v is None:
                continue
            out.append({
                "lang": lg["lang"], "layer": layer, "feature": fid,
                "feature_name": params[fid]["Name"],
                "value": v["Value"],
                "value_label": codes.get(v["Code_ID"], {}).get("Description", "")
                if v["Code_ID"] else ("unknown" if v["Value"] == "?" else ""),
                "grambank_language": gid, "source": v["Source"],
            })
    return out


def grambank_indices(data: Path, langs: list[dict]) -> list[dict]:
    """Continuous Grambank morphology scores per language.

    fusion:     share of bound (vs free) grammatical marking, following the
                Boundness weights in Grambank's parameters.csv as used by
                Skirgard et al. (2023): Boundness 1 -> value counts as is,
                0.5 -> half weight, 0 -> free-marker feature, reverse-coded.
    flexivity:  share of features about allomorphy / stem alternation that
                are present (Flexivity = 1 in parameters.csv).
    Only binary 0/1 answers are used; "?" and multistate features are skipped.
    """
    params = read_csv(data / "grambank/cldf/parameters.csv")
    bound = {p["ID"]: float(p["Boundness"]) for p in params if p["Boundness"] != ""}
    flex = {p["ID"] for p in params if p["Flexivity"] == "1"}
    glotto_parent = {r["ID"]: r["Language_ID"] for r in read_csv(data / "glottolog/cldf/languages.csv")
                     if r["Level"] == "dialect" and r["Language_ID"]}
    gl = {r["ID"] for r in read_csv(data / "grambank/cldf/languages.csv")}
    vals = defaultdict(dict)
    for r in read_csv(data / "grambank/cldf/values.csv"):
        if r["Value"] in ("0", "1") and (r["Parameter_ID"] in bound or r["Parameter_ID"] in flex):
            vals[r["Language_ID"]][r["Parameter_ID"]] = int(r["Value"])
    out = []
    for lg in langs:
        gid = lg.get("grambank_glottocode") or lg["glottocode"]
        gid = gid if gid in gl else glotto_parent.get(gid, gid)
        row = {"lang": lg["lang"], "grambank_language": gid if gid in gl else ""}
        v = vals.get(gid, {})
        num = den = 0.0
        n_b = 0
        for f, b in bound.items():
            if f in v:
                w = 0.5 if b == 0.5 else 1.0
                x = v[f] if b > 0 else 1 - v[f]
                num += w * x
                den += w
                n_b += 1
        fx = [v[f] for f in flex if f in v]
        row["grambank_fusion"] = round(num / den, 4) if den else ""
        row["grambank_fusion_n"] = n_b
        row["grambank_flexivity"] = round(sum(fx) / len(fx), 4) if fx else ""
        row["grambank_flexivity_n"] = len(fx)
        out.append(row)
    return out


def glottolog_family(data: Path, langs: list[dict]) -> dict[str, str]:
    gl = {r["ID"]: r for r in read_csv(data / "glottolog/cldf/languages.csv")}
    out = {}
    for lg in langs:
        r = gl[lg["glottocode"]]
        fam = r["Family_ID"]
        out[lg["lang"]] = gl[fam]["Name"] if fam else ("Isolate" if r["Is_Isolate"] == "True" else "")
    return out


def byte_premium(data: Path, langs: list[dict]) -> list[dict]:
    rows = {r["lang"]: r for r in read_csv(data / "bp/all_merged_20240223.tsv", delimiter="\t")}
    eng = rows["eng_latn"]
    out = []
    for lg in langs:
        r = rows.get(lg["byte_premium_code"])
        if r is None:
            out.append({"lang": lg["lang"], "byte_premium_code": lg["byte_premium_code"]})
            continue
        # Tool convention: byte_coef columns are already relative to eng_latn
        # (eng = 1.0); `byte_coef` is the value the tool returns (NLLB >
        # FLORES > Bible priority, see `source`).
        out.append({
            "lang": lg["lang"], "byte_premium_code": lg["byte_premium_code"],
            "byte_premium": r["byte_coef"], "bp_source": r["source"],
            "bp_nllb": r["byte_coef_nllb"],
            "bp_flores_2000": r["byte_coef_flores_2000lines"],
            "bp_bible_whole": r["byte_coef_bible_whole"],
            "bytes_per_char": r["bytes_per_char"],
            "writing_type_arnett": r["writing_type"],
            "script_name_arnett": r["script_name"],
        })
        assert eng["byte_coef"] in ("1.0", "1")
    return out


def uriel(langs: list[dict]) -> tuple[list[dict], list[str]]:
    import lang2vec.lang2vec as l2v

    iso = {lg["lang"]: URIEL_ISO.get(lg["text_iso639_3"], lg["text_iso639_3"]) for lg in langs}
    isos = list(iso.values())
    names = {}
    rows = {lg["lang"]: {"lang": lg["lang"]} for lg in langs}
    fields = ["lang"]
    available = set(l2v.available_languages())
    for fs in URIEL_SETS:
        avail = [i for i in isos if i in available]
        feats = l2v.get_features(avail, fs, header=True)
        hdr = feats["CODE"]
        if fs not in names:
            names[fs] = hdr
        for lg in langs:
            vec = feats.get(iso[lg["lang"]])
            for h, x in zip(hdr, vec or [None] * len(hdr)):
                col = f"{fs}:{h}"
                rows[lg["lang"]][col] = "" if x in (None, "--") else x
        fields += [f"{fs}:{h}" for h in hdr]
    return list(rows.values()), fields


# ---------------------------------------------------------------- wide table
WIDE_WALS = ["81A", "82A", "83A", "85A", "86A", "87A", "90A", "20A", "21A", "22A",
             "26A", "30A", "31A", "32A", "44A", "49A", "98A", "101A", "45A", "77A"]
WIDE_GB = ["GB131", "GB132", "GB133", "GB136", "GB051", "GB053", "GB030", "GB170",
           "GB070", "GB409", "GB522", "GB415"]


def wide(langs, wl, gb, bp, fam):
    w = defaultdict(dict)
    for r in wl:
        w[r["lang"]][r["feature"]] = r["value_label"] + ("*" if r["is_fallback"] == "true" else "")
    g = defaultdict(dict)
    for r in gb:
        g[r["lang"]][r["feature"]] = r["value"]
    b = {r["lang"]: r for r in bp}
    rows = []
    for lg in langs:
        n_w = sum(1 for r in wl if r["lang"] == lg["lang"])
        n_g = sum(1 for r in gb if r["lang"] == lg["lang"])
        row = {
            "lang": lg["lang"], "name": lg["name"], "iso639_3": lg["iso639_3"],
            "glottocode": lg["glottocode"], "wals_code": lg["wals_code"],
            "glottolog_family": fam[lg["lang"]], "brief_family": lg["brief_family"],
            "iso15924": lg["iso15924"],
            "writing_type": b.get(lg["lang"], {}).get("writing_type_arnett", ""),
            "byte_premium": b.get(lg["lang"], {}).get("byte_premium", ""),
            "n_wals_selected": n_w, "n_grambank_selected": n_g,
        }
        for f in WIDE_WALS:
            row[f"wals_{f}"] = w[lg["lang"]].get(f, "")
        for f in WIDE_GB:
            row[f"gb_{f}"] = g[lg["lang"]].get(f, "")
        rows.append(row)
    fields = list(rows[0].keys())
    return rows, fields


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-uriel", action="store_true")
    a = ap.parse_args()

    langs = read_csv(CONFIG)
    assert len(langs) == 50, len(langs)
    wl = wals_long(a.data, langs)
    write_csv(a.out / "wals_values.csv", wl, list(wl[0].keys()))
    gb = grambank_long(a.data, langs)
    write_csv(a.out / "grambank_values.csv", gb, list(gb[0].keys()))
    bp = byte_premium(a.data, langs)
    write_csv(a.out / "byte_premium.csv", bp,
              ["lang", "byte_premium_code", "byte_premium", "bp_source", "bp_nllb",
               "bp_flores_2000", "bp_bible_whole", "bytes_per_char",
               "writing_type_arnett", "script_name_arnett"])
    gi = grambank_indices(a.data, langs)
    write_csv(a.out / "grambank_indices.csv", gi, list(gi[0].keys()))
    fam = glottolog_family(a.data, langs)
    rows, fields = wide(langs, wl, gb, bp, fam)
    write_csv(a.out / "features_wide.csv", rows, fields)
    if not a.no_uriel:
        ur, uf = uriel(langs)
        write_csv(a.out / "uriel_syntax.csv", ur, uf)
    print(f"wals rows={len(wl)} grambank rows={len(gb)} languages={len(langs)}")


if __name__ == "__main__":
    main()
