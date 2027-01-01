#!/usr/bin/env python3
"""Build the data file behind the results website (docs/).

    python scripts/site/build_site_data.py                          # reads interim/ from origin/progress
    python scripts/site/build_site_data.py --interim build/interim  # or a local scripts/interim.py output

Writes ``docs/data/results.json`` (everything the pages show) and copies a few tables to ``docs/data/`` as CSV
downloads. Every number on the site comes from here: the registered analysis build (``confirmatory.json``,
``summary.json``, ``tables/*.csv``), the exploratory content-share probe run on ``results/``, the
counterfactual example sentences in ``paper/tables/cf_examples.tex`` and the short register in
``docs/NEGATIVE_RESULTS.md``. The pages interpret nothing beyond what these sources already say. No weights.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "data"
SESOI = 0.07

# Plain names for counterfactual variants (same wording as the paper's Appendix C).
VARIANT_NAMES = {
    "identity": "Identity (parse and relinearize, no change)",
    "sov": "Subject-object-verb order (S-O-V-X)",
    "xov": "Rigid verb-final order (X-O-V)",
    "vso": "Verb-subject-object order",
    "head_final": "Head-final phrases (postpositions + relative clauses first)",
    "consistent_head_final": "Consistently head-final (verb-final + postpositions + case)",
    "postpositions": "Postpositions instead of prepositions",
    "relcl_pre": "Relative clauses before the noun",
    "gender_add": "Artificial grammatical gender added",
    "case": "Case suffixes on nouns",
    "case_pron": "Case suffixes on nouns and pronouns",
    "sov_case": "SOV order + case on nouns",
    "sov_case_pron": "SOV order + case on nouns and pronouns",
    "vso_case": "VSO order + case on nouns",
    "prodrop": "Subject pronouns dropped (lossy)",
    "parsenoise": "Parse-noise control (random sibling swaps, English order kept)",
    "head_initial": "Head-initial phrases (prepositions + relative clauses after)",
    "romanize": "Romanized script (Devanagari to Latin)",
    "ipa": "Phonemic (IPA) spelling (lossy)",
    "prepositions": "Prepositions instead of postpositions",
    "relcl_post": "Relative clauses after the noun",
    "gender_remove": "Grammatical gender removed (lossy)",
    "svo": "Subject-verb-object order",
    "fusionalize": "Fusionalized morphology (cumulative exponence)",
    "flexive": "Flexive morphology (stem changes)",
    "localshuffle": "Words shuffled in 3-word windows, every sentence",
    "localshuffle_p25": "Words shuffled in 3-word windows, 25% of sentences",
    "localshuffle_p10": "Words shuffled in 3-word windows, 10% of sentences",
}
BASE_NAMES = {"eng": "English", "hin": "Hindi", "tur": "Turkish"}


def fetch_interim(ref: str, dest: Path) -> Path:
    subprocess.run(["git", "-C", str(ROOT), "fetch", "-q", "origin", ref.split("/", 1)[-1]], check=False)
    archive = subprocess.run(["git", "-C", str(ROOT), "archive", ref, "interim"], check=True,
                             capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    return dest / "interim"


def read_csv(p: Path) -> list[dict]:
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(x, nd: int = 6):
    if x in (None, "", "nan", "NaN"):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if math.isnan(v):
        return None
    return round(v, nd)


def pair(x, nd: int = 6):
    if not x or len(x) != 2 or x[0] is None:
        return None
    return [fnum(x[0], nd), fnum(x[1], nd)]


def test_row(t: dict | None) -> dict | None:
    """The fields of one fitted contrast the site shows."""
    if not t or "est" not in t:
        return None
    return {k: v for k, v in {
        "est": fnum(t.get("est")), "ci90": pair(t.get("ci90")), "ci95": pair(t.get("ci95")),
        "pct": fnum(t.get("pct_change"), 2), "p_tost": fnum(t.get("p_tost"), 4), "verdict": t.get("verdict"),
        "n_seeds": t.get("n_seeds"), "provisional": t.get("provisional"), "size_mb": t.get("size_mb"),
        "ci_holm": pair(t.get("ci_holm")), "p_holm": fnum(t.get("p_holm"), 4),
    }.items() if v is not None}


# --------------------------------------------------------------------------- sections

def meta(interim: Path, summary: dict) -> dict:
    m = json.loads((interim / "interim.json").read_text())
    return {"generated": m.get("generated"), "main_sha": (m.get("main_sha") or "")[:10], "n_runs": m.get("n_included"),
            "prereg_commit": (m.get("tag") or "")[:8], "gate_outcome": m.get("gate"),
            "n_runs_analysis": summary.get("n_runs"), "sesoi": SESOI}


def completeness(interim: Path) -> list[dict]:
    """Arm completeness table from INTERIM.md (same source as docs/generated/VERDICTS.md)."""
    md = (interim / "INTERIM.md").read_text()
    m = re.search(r"## Arm completeness\n(.*?)\n## ", md, re.DOTALL)
    rows = []
    if not m:
        return rows
    for line in m.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or cells[0] in ("Group", "") or set(cells[0]) <= {"-", ":"}:
            continue
        mm = re.match(r"(\d+)\s*/\s*(\d+)", cells[2])
        if not mm:
            continue
        group = re.sub(r"\s*\*\(later\)\*", "", cells[0]).replace("*", "").strip()
        rows.append({"group": group, "arm": cells[1], "done": int(mm.group(1)),
                     "planned": int(mm.group(2)), "state": cells[3]})
    return rows


def gates(summary: dict) -> dict:
    g = summary["gates"]
    out = []
    for c in g["checks"]:
        row = {"gate": c["gate"], "question": c["question"], "statistic": c.get("statistic"),
               "value": fnum(c.get("value"), 3), "threshold": c.get("threshold"), "passed": c.get("passed"),
               "status": c.get("status"), "reported_only": bool(c.get("reported_only"))}
        if c["gate"] == "G2":
            p = c.get("primary", {})
            s = c.get("secondary_opensubtitles", {})
            row["one_adjacent_swap"] = fnum(p.get("one_adjacent_swap"), 3)
            row["opensubtitles"] = {"rho": fnum(s.get("rho"), 3), "ci": pair(s.get("boot_ci"), 3), "n": s.get("n_langs")}
        if c["gate"] == "G3":
            row["per_language"] = {k: fnum(v, 5) for k, v in c.get("per_language_variance", {}).items()}
            row["var_between_translation"] = fnum(c.get("var_between_translation"), 5)
            row["var_between_language"] = fnum(c.get("var_between_language"), 5)
        if c["gate"] == "G1a":
            row["components"] = {k: fnum(v, 4) for k, v in c.get("components", {}).items()}
        out.append(row)
    agree = {k: fnum(v.get("rho"), 3) for k, v in g.get("baseline_agreement", {}).items()}
    arch = {k: fnum(v.get("rho"), 3) for k, v in g.get("architecture_agreement", {}).items()}
    return {"checks": out, "decision": g.get("decision", {}), "baseline_agreement": agree,
            "architecture_agreement": arch}


def hypotheses(conf: dict) -> list[dict]:
    rows = []
    lp = conf.get("low_power_rule", {})
    h1, h2, h3, h4, h2b, h1b = (conf.get(k, {}) for k in ("H1", "H2", "H3", "H4", "H2b", "H1b"))
    rows.append({"id": "H1b", "claim": h1b.get("claim"), "verdict": h1b.get("verdict"), "provisional": h1b.get("provisional"),
                 "arm": "UN English, 5 / 50 / 500 MB", "page": "grammar.html#h1b",
                 "per_size": [test_row(p) for p in h1b.get("per_size", [])]})
    rows.append({"id": "H4", "claim": h4.get("claim"), "verdict": h4.get("verdict"), "arm": "Bible edits: English, Hindi",
                 "page": "grammar.html#h4", "n_pass": h4.get("n_pass_both"), "n_tests": h4.get("n_confirmatory")})
    rows.append({"id": "H2b", "claim": h2b.get("claim"), "verdict": h2b.get("verdict"), "arm": "Bible edits: Turkish",
                 "page": "grammar.html#h2b", "primary": test_row(h2b.get("primary")),
                 "bytes": test_row((h2b.get("secondary") or {}).get("tokenizer_B"))})
    rows.append({"id": "H1", "claim": h1.get("claim"), "verdict": h1.get("verdict"), "arm": "Bible, 49 natural languages",
                 "page": "languages.html#tests", "primary": test_row(h1.get("primary")),
                 "low_powered": h1.get("low_powered"), "residual_sd": fnum((lp.get("H1") or {}).get("value"), 3)})
    rows.append({"id": "H2", "claim": h2.get("claim"), "verdict": h2.get("verdict"), "arm": "Bible, 49 natural languages",
                 "page": "languages.html#tests", "primary": test_row(h2.get("primary")), "low_powered": h2.get("low_powered")})
    p3 = h3.get("primary", {})
    rows.append({"id": "H3", "claim": h3.get("claim"), "verdict": h3.get("verdict"), "arm": "Bible, 49 natural languages",
                 "page": "languages.html#tests",
                 "delta_r2": {k: fnum(v, 3) for k, v in (p3.get("delta_adj_r2") or {}).items()},
                 "lower95": {k: fnum(v, 3) for k, v in (p3.get("lower95_one_sided") or {}).items()}})
    return rows


def h1b(conf: dict, tables: Path) -> dict:
    h = conf["H1b"]
    series = [{"variant": "xov", "role": "confirmatory", "per_size": [test_row(p) for p in h["per_size"]]}]
    for v, s in (h.get("secondary") or {}).items():
        series.append({"variant": v, "role": "secondary", "per_size": [test_row(p) for p in s["per_size"]]})
    if h.get("consistent_head_final"):
        series.append({"variant": "consistent_head_final", "role": "exploratory",
                       "per_size": [test_row(p) for p in h["consistent_head_final"]]})
    pn = h.get("parse_noise") or {}
    if pn:
        series.append({"variant": "parsenoise", "role": "control", "per_size": [test_row(p) for p in pn["per_size"]]})
    pc = h.get("positive_control") or {}
    doses = defaultdict(list)
    for ps in pc.get("per_size", []):
        for d in ps.get("doses", []):
            r = test_row(d)
            r["shows_sensitivity"] = d.get("shows_sensitivity")
            doses[d["variant"]].append(r)
    for v in ("localshuffle_p10", "localshuffle_p25", "localshuffle"):
        if doses.get(v):
            series.append({"variant": v, "role": "positive control", "per_size": doses[v]})
    for s in series:
        s["name"] = VARIANT_NAMES.get(s["variant"], s["variant"])
    sl = h.get("slope_per_doubling") or {}
    cap = read_csv(tables / "capacity_arm.csv") if (tables / "capacity_arm.csv").is_file() else []
    return {"verdict": h.get("verdict"), "provisional": h.get("provisional"), "series": series,
            "slope": {"est": fnum(sl.get("est"), 5), "ci95": pair(sl.get("ci95"), 5), "p": fnum(sl.get("p"), 4)},
            "positive_control_pass": pc.get("pass"), "informative": h.get("informative"),
            "capacity": [{"params": c["params_label"], "n_params": fnum(c["n_params"], 0), "d": fnum(c["d"]),
                          "n_seeds": int(float(c["n_seeds"])), "d_10m": fnum(c["d_10m"]),
                          "ci_10m": [fnum(c["lo_10m"]), fnum(c["hi_10m"])]} for c in cap]}


def counterfactual(conf: dict, tables: Path) -> dict:
    desc = read_csv(tables / "counterfactual_descriptive.csv")
    h4 = {(t["base"], t["variant"]): t for t in conf["H4"]["transforms"]}
    rows = []
    for r in desc:
        key = (r["base"], r["variant"])
        t = h4.get(key) if r["tokenizer"] == "bpe" else None
        row = {"base": r["base"], "base_name": BASE_NAMES.get(r["base"], r["base"]), "variant": r["variant"],
               "name": VARIANT_NAMES.get(r["variant"], r["variant"]), "tokenizer": r["tokenizer"],
               "class": r["cls"], "confirmatory": r["cls"] == "confirmatory", "n_seeds": int(r["n_seeds"]),
               "d": fnum(r["d_mean_log2_bits"]), "d_ci95": [fnum(r["d_mean_log2_bits_lo"]), fnum(r["d_mean_log2_bits_hi"])],
               "d_auc": fnum(r["d_auc_norm"], 5), "d_auc_ci95": [fnum(r["d_auc_norm_lo"], 5), fnum(r["d_auc_norm_hi"], 5)]}
        if t:
            s1, s2 = t.get("step1", {}), t.get("step2", {})
            row.update({"tost": test_row(s1), "speed": {"est": fnum(s2.get("est"), 5), "ci_holm": pair(s2.get("ci_holm"), 5)},
                        "speed_threshold": fnum(t.get("speed_threshold"), 5), "converges": t.get("converges"),
                        "speed_effect": t.get("speed_effect")})
        rows.append(row)
    signed = []
    for k, s in (conf["H4"].get("signed") or {}).items():
        signed.append({"id": k, "claim": s.get("claim"), "est": fnum(s.get("est"), 5), "verdict": s.get("verdict"),
                       "status": s.get("status"), "bound95": fnum(s.get("bound95_one_sided"), 5)})
    h2b = conf.get("H2b", {})
    fl = (h2b.get("secondary_variants") or {}).get("flexive", {})
    return {"rows": rows, "signed": signed, "h4_verdict": conf["H4"].get("verdict"),
            "h4_n_pass": conf["H4"].get("n_pass_both"), "h4_n": conf["H4"].get("n_confirmatory"),
            "h2b": {"verdict": h2b.get("verdict"), "bpe": test_row(h2b.get("primary")),
                    "bytes": test_row((h2b.get("secondary") or {}).get("tokenizer_B")),
                    "flexive_bpe": test_row(fl.get("tokenizer_A")), "flexive_bytes": test_row(fl.get("tokenizer_B"))},
            "examples": cf_examples()}


TEX = [(r"\={\i}", "ī"), (r"\=a", "ā"), (r"\=e", "ē"), (r"\=o", "ō"), (r"\=u", "ū"), (r"\.m", "ṃ"), (r"\'s", "ś"),
       (r"\d{r}", "ṛ"), (r"\d{t}", "ṭ"), (r"\d{d}", "ḍ"), (r"\d{n}", "ṇ"), (r"\allowbreak{}", ""), (r"\_", "_"),
       (r"\ ", " ")]


def detex(s: str) -> str:
    for a, b in TEX:
        s = s.replace(a, b)
    s = re.sub(r"\\texttt\{(.*?)\}", r"\1", s)
    return s.replace("{", "").replace("}", "").strip()


def cf_examples() -> dict:
    p = ROOT / "paper" / "tables" / "cf_examples.tex"
    out = {}
    if not p.is_file():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("%") or "&" not in line:
            continue
        cells = [detex(c) for c in line.rstrip().rstrip("\\").split("&")]
        if len(cells) < 4:
            continue
        name = cells[0].replace("UN ", "")
        m = re.match(r"(eng|hin|tur)-cf-(.+)", name)
        if m:
            out[f"{m.group(1)}:{m.group(2)}"] = {"before": cells[2], "after": cells[3]}
    return out


def languages(tables: Path, conf: dict) -> dict:
    info = {r["lang"]: r for r in read_csv(tables / "languages_used.csv")}
    seed = defaultdict(dict)
    for r in read_csv(tables / "seed_summary.csv"):
        if r["arm"] in ("bible", "bible-ngram-char", "bible-ngram", "bible-llama") and r["metric"] in ("mean_log2_bits", "final_bits_per_item"):
            seed[(r["arm"], r["tokenizer"], r["lang"])][r["metric"]] = r
    ranks = {}
    for r in read_csv(tables / "rankings.csv"):
        if r["arm"] in ("bible", "bible-ngram-char"):
            ranks[(r["arm"], r["tokenizer"], r["lang"])] = r
    norm = {(r["tokenizer"], r["lang"]): r for r in read_csv(tables / "normalization_values.csv") if r["arm"] == "bible"}
    not_coded = set(conf.get("not_coded_langs", []))
    langs = []
    for code, i in info.items():
        def ms(arm, tok, code=code):
            s = seed.get((arm, tok, code), {})
            m, b = s.get("mean_log2_bits"), s.get("final_bits_per_item")
            rk = ranks.get((arm, tok, code), {})
            if not m:
                return None
            return {"mean": fnum(m["mean"]), "ci": [fnum(m["ci_lo"]), fnum(m["ci_hi"])], "sd": fnum(m["sd"], 5),
                    "n_seeds": int(m["n_seeds"]), "bits_per_verse": fnum(b["mean"], 1) if b else None,
                    "rank": int(float(rk["rank"])) if rk else None,
                    "rank_ci": [int(float(rk["rank_lo"])), int(float(rk["rank_hi"]))] if rk else None}
        nv = norm.get(("bpe", code), {})
        langs.append({
            "code": code, "name": i["name"], "family": i["family"], "word_order": i["word_order"],
            "morphology": i["morphology"], "script_type": i["script_type"], "translation_style": i["translation_style"],
            "edition_year": int(float(i["edition_year"])) if i.get("edition_year") else None,
            "high_risk": i.get("high_risk") == "True", "byte_premium": fnum(i.get("byte_premium"), 3),
            "space_separated": i.get("space_separated") == "1", "typology_incomplete": code in not_coded,
            "bpe": ms("bible", "bpe"), "byte": ms("bible", "byte"), "char5": ms("bible-ngram-char", "byte"),
            "llama": ms("bible-llama", "bpe"),
            "per_char": fnum(nv.get("per_char")), "per_byte": fnum(nv.get("per_byte")), "per_word": fnum(nv.get("per_word")),
        })
    langs.sort(key=lambda r: (r["bpe"] or {}).get("mean") or 99)
    return {"languages": langs}


def curves(tables: Path) -> dict:
    out = defaultdict(lambda: defaultdict(list))
    for r in read_csv(tables / "curves_seed_mean.csv"):
        if r["arm"] == "bible":
            out[r["tokenizer"]][r["lang"]].append([fnum(r["frac"], 3), fnum(r["y"], 2)])
    return {tok: {k: sorted(v) for k, v in d.items()} for tok, d in out.items()}


def scale(tables: Path, summary: dict) -> dict:
    res = defaultdict(list)
    seeds = {}
    for r in read_csv(tables / "seed_summary.csv"):
        if r["metric"] == "mean_log2_bits" and r["arm"] in ("un-5mb", "un-50mb", "un-500mb", "os-5mb", "os-smax") and "-cf-" not in r["lang"]:
            seeds[(r["arm"], r["lang"])] = r
    for r in read_csv(tables / "rankings.csv"):
        if r["arm"] in ("un-5mb", "un-50mb", "un-500mb", "os-5mb", "os-smax"):
            s = seeds.get((r["arm"], r["lang"]), {})
            res[r["arm"]].append({"lang": r["lang"], "mean": fnum(r["mean"]), "rank": int(float(r["rank"])),
                                  "rank_ci": [int(float(r["rank_lo"])), int(float(r["rank_hi"]))],
                                  "ci": [fnum(s.get("ci_lo")), fnum(s.get("ci_hi"))], "n_seeds": int(s["n_seeds"]) if s else None})
    names = {"arb": "Arabic", "cmn": "Mandarin", "eng": "English", "fra": "French", "rus": "Russian", "spa": "Spanish",
             "fin": "Finnish", "hun": "Hungarian", "pes": "Persian", "tur": "Turkish"}
    return {"arms": {k: sorted(v, key=lambda x: x["rank"]) for k, v in res.items()}, "names": names}


def content_share() -> dict | None:
    """Exploratory content-vs-language decomposition, recomputed from results/ (scripts/content_share_probe.py)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import content_share_probe as csp
    except ImportError as e:  # pragma: no cover - reported, not fatal
        print(f"content share skipped: {e}", file=sys.stderr)
        return None
    with tempfile.TemporaryDirectory() as td:
        j = Path(td) / "cs.json"
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            csp.main(["--json", str(j)])
        d = json.loads(j.read_text())
    a, b, c = d["A"], d["B"], d["C"]
    return {"n_languages": d["n_languages"], "n_verses": d["n_verses"],
            "shares": {k: fnum(b[k], 4) for k in ("verse", "language", "interaction")},
            "shares_ci90": {k: pair(v, 4) for k, v in b["ci90"].items()},
            "bytes_ratio": fnum(a["bytes_ratio"], 2), "bits_ratio": fnum(a["bits_ratio"], 2),
            "elasticity": fnum(a["elasticity"], 3), "elasticity_ci90": pair(a["elasticity_ci90"], 3),
            "verse_r2_english_words": fnum(c["verse_r2_english_words"], 3),
            "pairwise_r_median": fnum(c["pairwise_r_centred"]["median"], 3),
            "other_models": {k: {kk: fnum(v.get(kk), 4) for kk in ("verse", "language", "interaction", "elasticity")} | {"label": v.get("arm")}
                             for k, v in d["E"].items() if isinstance(v, dict) and "verse" in v}}


def negative_register() -> list[dict]:
    """The 'short version' table of docs/NEGATIVE_RESULTS.md, as rows."""
    md = (ROOT / "docs" / "NEGATIVE_RESULTS.md").read_text(encoding="utf-8")
    m = re.search(r"## The short version\n(.*?)\n## ", md, re.DOTALL)
    rows = []
    if not m:
        return rows
    for line in m.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not cells[0].isdigit():
            continue
        rows.append({"n": int(cells[0]), "text": cells[1], "status": cells[2], "where": cells[3]})
    return rows


def not_run() -> list[str]:
    md = (ROOT / "docs" / "NEGATIVE_RESULTS.md").read_text(encoding="utf-8")
    m = re.search(r"## 1a\. Registered or planned work that was not run\n(.*?)\n## ", md, re.DOTALL)
    if not m:
        return []
    items, cur = [], None
    for line in m.group(1).splitlines():
        if line.startswith("- "):
            cur = line[2:].strip()
            items.append(cur)
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
    return items


def script_controls(summary: dict) -> list[dict]:
    out = []
    for s in summary["gates"].get("script_controls", []):
        out.append({"lang": s["lang"], "twin": s["twin"], "tokenizer": s["tokenizer"], "log2_ratio": fnum(s["log2_ratio"])})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--interim", type=Path, help="a scripts/interim.py output dir (default: origin/progress)")
    ap.add_argument("--ref", default="origin/progress")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-content-share", action="store_true")
    args = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as td:
        interim = args.interim or fetch_interim(args.ref, Path(td))
        an = interim / "analysis"
        tables = an / "tables"
        conf = json.loads((an / "confirmatory.json").read_text())
        summary = json.loads((an / "summary.json").read_text())
        data = {
            "meta": meta(interim, summary), "completeness": completeness(interim), "gates": gates(summary),
            "hypotheses": hypotheses(conf), "h1b": h1b(conf, tables), "counterfactual": counterfactual(conf, tables),
            "languages": languages(tables, conf)["languages"], "curves": curves(tables), "scale": scale(tables, summary),
            "script_controls": script_controls(summary),
            "content_share": None if args.no_content_share else content_share(),
            "negative": negative_register(), "not_run": not_run(),
        }
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "results.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                                               encoding="utf-8")
        for name in ("rankings.csv", "counterfactual_descriptive.csv", "seed_summary.csv", "languages_used.csv"):
            if (tables / name).is_file():
                shutil.copy(tables / name, args.out / name)
    kb = (args.out / "results.json").stat().st_size / 1024
    print(f"wrote {(args.out / 'results.json').relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out} "
          f"({kb:.0f} KB) from the build of {data['meta']['generated']} ({data['meta']['n_runs']} runs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
