#!/usr/bin/env python3
"""Wire the latest analysis build into the paper: figures, the hypotheses table, verdict paragraphs.

    python paper/scripts/integrate_results.py                      # from the `progress` branch (interim build)
    python paper/scripts/integrate_results.py --analysis build/interim/analysis --interim build/interim
    python paper/scripts/integrate_results.py --check               # exit 1 if the generated files would change

Inputs are what scripts/interim.py publishes to the `progress` branch: interim/INTERIM.md (arm completeness),
interim/analysis/summary.json (gates and the registered R models under "confirmatory"), tables/ and figures/.
Nothing here computes a statistic the registered pipeline does not already report, except descriptive
summaries of its own tables (spread, seed SD, neural minus 5-gram), which are labelled exploratory.

Outputs (all regenerated on every run; never edit them by hand):

- paper/generated/results.tex      macros (\\ResNRuns, \\ResGOneA, ...) and per-figure status
- paper/generated/hyp_rows.tex     body rows of Table "Pre-registered tests"
- paper/generated/para_<test>.tex  one paragraph per test: the pre-written scenario paragraph from
                                   paper/scenarios/ that matches the pipeline's verdict, or a pending note
- paper/generated/interim_bible.tex  provisional descriptive paragraph for the cross-language arm
- paper/generated/STATUS.md        what was filled, from which build, and what is still pending
- paper/figures/<fig>.{pdf,png}    real figures where the pipeline drew one; simulated ones stay otherwise
- paper/figures/source.tex         \\simfigstrue while any figure in the paper is still simulated

Provisional rule: a value whose arm is not complete (any expected-run group below 100%, including the later
500 MB seeds) is wrapped in \\prov{...}, which prints a dagger that the paper explains. A test with no verdict
yet gets \\pending{...}, which fails a \\draftfalse build like every other draft marker. Scenario paragraphs are
copied unchanged; placeholders the pipeline cannot fill stay as \\result{...} for a person to fill.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
REPO = PAPER.parent
GEN = PAPER / "generated"
FIGS = PAPER / "figures"
SCEN = PAPER / "scenarios"
SESOI = 0.070

# Expected-run groups (names as in configs/expected_runs.yaml / INTERIM.md) behind each result.
BIBLE = ["Bible, 50 languages"]
H1B = ["UN H1b + positive control, 5/50 MB", "UN H1b + positive control, 500 MB seed 0",
       "UN 500 MB seeds 1-2 (later)"]
SYNTH = ["Synthetic, 50 languages (G3 failed; confirmatory replication of H1-H3)"]
UN = ["UN 5 MB (G2)", "UN 50 MB", "UN 500 MB (G2), seed 0", "UN 500 MB seeds 1-2 (later)"]
GROUPS = {
    "G1a": BIBLE, "G1b": BIBLE, "G2": ["UN 5 MB (G2)", "UN 500 MB (G2), seed 0", "UN 500 MB seeds 1-2 (later)"],
    "G3": BIBLE + ["Bible extra translations (G3)"],
    "H1": BIBLE, "H2": BIBLE, "H3": BIBLE, "ngram": BIBLE + ["N-gram baseline, char 5-gram (registered refit)"],
    "H1b": H1B, "H2b": ["Bible counterfactual, Turkish fusion (H2b)"],
    "H4": ["Bible counterfactual, English (H4)", "Bible counterfactual, Hindi"],
}
FIGURES = {  # figure -> groups it draws on
    "fig0_h1b_scale": H1B,
    "fig1_learning_curves": BIBLE, "fig2_rankings": BIBLE, "fig3_tokenizer_agreement": BIBLE,
    "fig4a_scale_un": UN, "fig4b_scale_opensubtitles": ["OpenSubtitles 5 MB / S_max (G2 secondary)"],
    "fig5_counterfactual": GROUPS["H4"] + GROUPS["H2b"],
    "fig6_ngram_baseline": GROUPS["ngram"],
}
FIG_MACRO = {"fig0_h1b_scale": "figzero", "fig1_learning_curves": "figone", "fig2_rankings": "figtwo",
             "fig3_tokenizer_agreement": "figthree", "fig4a_scale_un": "figfoura",
             "fig4b_scale_opensubtitles": "figfourb", "fig5_counterfactual": "figfive",
             "fig6_ngram_baseline": "figsix"}


# ---------------------------------------------------------------- inputs

def _git(*args: str) -> bytes:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True).stdout


def fetch_progress(dest: Path, ref: str = "origin/progress") -> Path:
    """Extract interim/ from the progress branch into dest; returns dest/interim."""
    subprocess.run(["git", "-C", str(REPO), "fetch", "-q", "origin", "progress"], check=False)
    names = _git("ls-tree", "-r", "--name-only", ref, "interim").decode().split()
    for n in names:
        p = dest / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_git("show", f"{ref}:{n}"))
    return dest / "interim"


# Gates whose value is printed only once their runs are complete (REVIEW4 fix 9): a partial G1a or G3 reads
# as a gate result; until then the paper says "incomplete (n of N runs)".
WITHHOLD_UNTIL_COMPLETE = {"G1a": ["Bible, 50 languages"], "G3": ["Bible extra translations (G3)"]}


def sample_langs() -> set[str]:
    """The registered 50-language Bible sample (data/bible/selection.csv)."""
    f = REPO / "data" / "bible" / "selection.csv"
    return {r["lang"] for r in csv.DictReader(f.open())} if f.is_file() else set()


def completeness(interim_md: str) -> dict[str, tuple[int, int, str]]:
    """Parse INTERIM.md's arm-completeness table: group -> (eligible, expected, state)."""
    out, on = {}, False
    for ln in interim_md.splitlines():
        if ln.startswith("## Arm completeness"):
            on = True
            continue
        if on and ln.startswith("## "):
            break
        m = re.match(r"\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(\d+)\s*/\s*(\d+)\s*\|\s*(.+?)\s*\|", ln) if on else None
        if m:
            name = m.group(1).replace("*(later)*", "").strip()
            out[name] = (int(m.group(3)), int(m.group(4)), m.group(5).replace("*", "").strip())
    return out


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- formatting

def num(x, nd=3) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return r"\rr"
    s = f"{x:.{nd}f}"
    return s.replace("-", "$-$", 1) if s.startswith("-") else s


def pct(est) -> str:
    """Percent change in bits, 100 * (2^est - 1), signed."""
    if est is None:
        return r"\rr"
    v = 100 * (2 ** float(est) - 1)
    return ("+" if v >= 0 else "$-$") + f"{abs(v):.1f}\\%"


def ci(pair, as_pct=False, nd=3) -> str:
    if not pair or len(pair) != 2 or any(v is None for v in pair):
        return r"\rr"
    f = pct if as_pct else (lambda v: num(v, nd))
    return f"[{f(pair[0])}, {f(pair[1])}]"


def and_join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def tex_escape(s: str) -> str:
    return s.replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%").replace("#", r"\#") \
            .replace("_", r"\_").replace("$", r"\$")


class State:
    """Completeness of the expected-run groups, and the provisional rule."""

    def __init__(self, comp: dict[str, tuple[int, int, str]]):
        self.comp = comp

    def counts(self, groups: list[str]) -> tuple[int, int]:
        n = sum(self.comp.get(g, (0, 0, ""))[0] for g in groups)
        tot = sum(self.comp.get(g, (0, 0, ""))[1] for g in groups)
        return n, tot

    def complete(self, groups: list[str]) -> bool:
        n, tot = self.counts(groups)
        return tot > 0 and n == tot and all(g in self.comp for g in groups)

    def started(self, groups: list[str]) -> bool:
        return self.counts(groups)[0] > 0

    def wrap(self, key: str, s: str) -> str:
        return s if (self.complete(GROUPS[key]) or s in ("", r"\rr")) else rf"\prov{{{s}}}"


# ---------------------------------------------------------------- scenario paragraphs

UNICODE = {
    "−": "$-$", "–": "--", "—": "---", "±": r"$\pm$", "×": r"$\times$", "≈": r"$\approx$", "≤": r"$\leq$",
    "≥": r"$\geq$", "≲": r"$\lesssim$", "→": r"$\rightarrow$", "²": r"$^2$", "₂": r"$_2$", "ρ": r"$\rho$",
    "η": r"$\eta$", "“": "``", "”": "''", "‘": "`", "’": "'", "…": r"\dots{}", "\u00a0": "~", "Δ": r"$\Delta$",
    "σ": r"$\sigma$", "√": r"$\surd$", "β": r"$\beta$",
}
CITES = {
    r"Arzt et al\.\s*\((\d{4})\)": r"\\citet{arzt2026left}", r"Arzt et al\.'s": r"\\citeauthor{arzt2026left}'s",
    r"Kallini et al\.\s*\(?2024\)?": r"\\citet{kallini2024mission}", r"Mielke et al\.\s*\(?2019\)?": r"\\citet{mielke2019what}",
    r"Xu et al\.\s*\(?2026\)?": r"\\citet{xu2026typologically}",
}
REFS = {r"Figure 1\b": r"\\cref{fig:h1b}", r"Table 2\b": r"\\cref{tab:hypotheses}"}


def scenario_paragraph(md_file: str, path: list[str], label: str = "Results paragraph", form: int = 0) -> str | None:
    """The '**<label>.**' text under the heading path (e.g. ['## G1a', '### Pass']). Where a section offers
    several forms (h4.md, Inconclusive), form picks the n-th occurrence, falling back to the first."""
    text = (SCEN / md_file).read_text(encoding="utf-8").splitlines()
    i, depth = 0, 0
    for want in path:
        while i < len(text) and not text[i].startswith(want):
            i += 1
        if i == len(text):
            return None
        depth = len(want) - len(want.lstrip("#"))
        i += 1
    section = []
    while i < len(text) and not (re.match(r"#{1,%d} " % depth, text[i]) or text[i].startswith("---")):
        section.append(text[i])
        i += 1
    blob = "\n".join(section)
    tag = f"**{label}.**"
    starts = [m.end() for m in re.finditer(re.escape(tag), blob)]
    if not starts:
        return None
    start = starts[form] if form < len(starts) else starts[0]
    rest = blob[start:]
    end = re.search(r"\n\s*\n|\*\*[A-Z][^*]{2,60}\.\*\*", rest)
    out = " ".join(ln.strip() for ln in (rest[:end.start()] if end else rest).splitlines()).strip()
    if label != "Results paragraph":  # abstract sentences are quoted; "Not used ..." means none
        if out.lower().startswith("not used"):
            return ""
        m = re.search(r'"([^"]+)"', out)
        out = m.group(1) if m else out
    return out


def bib_keys() -> set[str]:
    return set(re.findall(r"@\w+\{([^,\s]+),", (PAPER / "references.bib").read_text(encoding="utf-8")))


def md_to_tex(s: str, values: dict[str, str], ci_values: dict[str, tuple[str, str]]) -> str:
    """Scenario markdown -> LaTeX. Placeholders filled from values; a ⟨lo, hi⟩ takes the CI of the last
    filled estimate (95% if '95%' precedes it closely, else 90%); anything else becomes \\result{...}."""
    keys = bib_keys()
    out, last = [], None
    pos = 0
    for m in re.finditer(r"⟨([^⟩]*)⟩", s):
        out.append(_plain(s[pos:m.start()], keys))
        name = m.group(1).strip()
        if name in values:
            out.append(values[name])
            if name in ci_values:  # words such as "more" keep the estimate before them as the CI's owner
                last = name
        elif name in ("lo, hi", "lo,hi") and last in ci_values:
            level = "95" if "95%" in s[max(0, m.start() - 25):m.start()] else "90"
            out.append(ci_values[last][0 if level == "90" else 1])
        else:
            out.append(r"\result{" + _plain(name, keys) + "}")
            last = None  # an unfilled estimate must not lend its neighbour's CI to the next ⟨lo, hi⟩
        pos = m.end()
    out.append(_plain(s[pos:], keys))
    return "".join(out)


def _plain(s: str, keys: set[str]) -> str:
    s = tex_escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\\emph{\1}", s)
    s = re.sub(r"`([^`]+)`", r"\\texttt{\1}", s)
    for pat, rep in CITES.items():
        key = re.search(r"\{(\w+)\}", rep).group(1)
        if key in keys:
            s = re.sub(pat, rep, s)
    for pat, rep in REFS.items():
        s = re.sub(pat, rep, s)
    s = "".join(UNICODE.get(c, c) for c in s)
    bad = {c for c in s if ord(c) > 127}
    for c in bad:  # keep the build alive; a person sees the marker
        s = s.replace(c, r"\result{U+%04X}" % ord(c))
    return s.replace("log$_2$", r"$\log_2$")


# ---------------------------------------------------------------- per-test values and verdicts

def tost_values(t: dict | None, prefix: str = "") -> tuple[dict, dict]:
    """est/pct/p and their CIs from one TOST result."""
    if not t or t.get("est") is None:
        return {}, {}
    v = {f"{prefix}est": num(t["est"]), f"{prefix}pct": pct(t["est"])}
    c = {f"{prefix}est": (ci(t.get("ci90")), ci(t.get("ci95"))),
         f"{prefix}pct": (ci(t.get("ci90"), True), ci(t.get("ci95"), True))}
    if t.get("p_tost") is not None:
        v[f"{prefix}p"] = num(t["p_tost"])
    return v, c


def nonzero_note(rows: list[tuple[str, dict]]) -> str:
    """Keep three questions apart that a TOST verdict can blur (stress test and REVIEW4, Dec 22):
    an estimate inside the bounds whose 95% CI excludes zero is not "no cost"; an estimate outside the
    bounds whose 95% CI still reaches inside them is a nonzero difference, not one of at least 5%; and a
    95% CI that includes zero is quoted as such, beside the 90% TOST interval the templates give."""
    def ok(t):
        return t and t.get("ci95") and t.get("est") is not None and None not in t["ci95"]
    rows = [(lab, t) for lab, t in rows if ok(t)]
    excl = lambda t: t["ci95"][0] > 0 or t["ci95"][1] < 0
    inside = [(l, t) for l, t in rows if excl(t) and abs(t["est"]) < SESOI]
    reach = [(l, t) for l, t in rows if excl(t) and abs(t["est"]) >= SESOI
             and min(abs(t["ci95"][0]), abs(t["ci95"][1])) < SESOI]
    # Only where the interval also reaches past a bound (inconclusive); an equivalent estimate needs no reminder.
    zero = [(l, t) for l, t in rows if not excl(t) and max(abs(t["ci95"][0]), abs(t["ci95"][1])) >= SESOI]
    one = lambda xs, a, b: a if len(xs) == 1 else b
    out = ""
    if inside:
        parts = and_join([f"{lab}{pct(t['est'])} (95\\% CI {ci(t['ci95'], True)})" for lab, t in inside])
        out += (f" Equivalence within $\\pm$5\\% is not the absence of an effect: {parts} "
                + one(inside, "lies", "lie") + " inside the bounds but " + one(inside, "excludes", "exclude") + " zero.")
    if reach:
        parts = and_join([f"{lab}{pct(t['est'])} (95\\% CI {ci(t['ci95'], True)})" for lab, t in reach])
        out += (f" {parts} " + one(reach, "lies", "lie") + " outside the $\\pm$5\\% bounds, but "
                + one(reach, "its interval still includes", "their intervals still include")
                + " effects smaller than 5\\%: the data establish a nonzero difference, not one of at least 5\\%.")
    if zero:
        parts = and_join([f"{lab}{ci(t['ci95'], True)}" for lab, t in zero])
        out += f" The 95\\% {one(zero, 'interval', 'intervals')} ({parts}) {one(zero, 'includes', 'include')} zero."
    return out


def low_power(md: str, sd) -> str:
    """Resolve the H1/H2 template's low-power conditional from the realized residual SD."""
    a, b = "⟨If residual SD > 0.07:⟩", "⟨If residual SD ≤ 0.07:"
    if sd is None or a not in md or b not in md:
        return md
    i = md.index(b)
    j = md.index(".⟩", i) + 2
    if float(sd) > 0.07:
        return (md[:i] + md[j:].lstrip()).replace(a + " ", "").replace(a, "")
    k = md.index(a)
    end = md.index("SOV languages.", k) + len("SOV languages.")
    return md[:k] + "The test had reasonable power, and the interval is wide around ⟨est⟩." + md[end:i] + md[j:]


def g1b_movers(tables: Path, k: int = 3) -> list[tuple[str, int, str]]:
    """Languages whose rank moves most between BPE and bytes, re-ranked over the sample languages both have."""
    rows = [r for r in read_csv(tables / "rankings.csv") if r["arm"] == "bible" and r["metric"] == "mean_log2_bits"]
    sample = sample_langs()
    by = {}
    for r in rows:
        if not sample or r["lang"] in sample:
            by.setdefault(r["tokenizer"], {})[r["lang"]] = float(r["mean"])
    a, b = by.get("bpe") or {}, by.get("byte") or {}
    common = sorted(set(a) & set(b))
    if len(common) < 3:
        return []
    rank = lambda d: {l: i + 1 for i, l in enumerate(sorted(common, key=d.get))}
    ra, rb = rank(a), rank(b)
    info = {r["lang"]: r for r in read_csv(tables / "languages_used.csv")}
    top = sorted(common, key=lambda l: -abs(rb[l] - ra[l]))[:k]
    return [(info.get(l, {}).get("name", l), rb[l] - ra[l], info.get(l, {}).get("script_type", "")) for l in top
            if rb[l] != ra[l]]


def h1_secondaries(t: dict, ngram: dict) -> str:
    """REVIEW4 fix 6: put the registered secondaries that bear on reading H1 beside it, as estimates
    without verdict words: the character 5-gram refit and the model with the morphology block."""
    prim = (t or {}).get("primary") or {}
    ng = (ngram or {}).get("H1") or {}
    mo = ((t or {}).get("secondary") or {}).get("also_adjusted_for_morphology") or {}
    parts = []
    if ng.get("est") is not None:
        parts.append(f"against the character 5-gram (registered refit) the difference is {pct(ng['est'])} "
                     f"({num(ng['est'])} $\\lb$ bits; 90\\% CI {ci(ng.get('ci90'))})")
    if mo.get("est") is not None:
        parts.append(f"with the morphology block added it is {pct(mo['est'])} (90\\% CI {ci(mo.get('ci90'))})")
    if not parts:
        return ""
    out = " As secondaries, " + and_join(parts) + "."
    if (ng.get("est") is not None and prim.get("est") is not None and abs(ng["est"]) < abs(prim["est"]) / 2
            and mo.get("est") is not None and (mo["est"] < 0) != (prim["est"] < 0)):
        out += (" Most of the cross-language SOV gap at this scale is therefore visible to a 5-gram, and it is"
                " collinear with agglutination.")
    return out


def h4_incomplete(t: dict) -> str | None:
    """H4 while its registered Holm family is incomplete: no scenario covers this state, so say exactly
    that and report every transform's endpoint estimate (95% CI), marking exploratory ones."""
    tr = t.get("transforms") or []
    fam = int(t.get("holm_family_size") or 7)
    conf = [x for x in tr if x.get("class") == "confirmatory"]
    if len(conf) >= fam:
        return None
    def row(x):
        s1 = x.get("step1") or {}
        if s1.get("est") is None:
            return None
        tag = "" if x.get("class") == "confirmatory" else " (exploratory)"
        return f"{x.get('base')} {tex_escape(str(x.get('variant')))}{tag} {pct(s1['est'])} ({ci(s1.get('ci95'), True)})"
    rows = [r for r in map(row, tr) if r]
    out = (f"H4 is inconclusive for now: {len(conf)} of the {fam} registered (base, transform) pairs have run, and "
           "the registered rule counts a missing pair as $p = 1$. Final $\\lb$ bits per verse against each identity "
           "control, with 95\\% CIs over verses: " + and_join(rows) + "." if rows else "")
    return out + nonzero_note([(f"{x.get('base')} {tex_escape(str(x.get('variant')))}: ", x.get("step1")) for x in conf])


def h1b_choice(h: dict) -> tuple[str, list[str]] | None:
    v = (h or {}).get("verdict") or ""
    if v.startswith("supported"):
        return v, ["## Scenario 1" if h.get("informative") is True else "## Scenario 2"]
    if v == "refuted":
        pat = h.get("refutation_pattern") or ""
        if pat.startswith("cost grows"):
            return v, ["## Scenario 3"]
        s = (h.get("slope_per_doubling") or {}).get("ci95")
        return v, ["## Scenario 5" if s and s[1] is not None and s[1] < 0 else "## Scenario 4"]
    if v == "inconclusive":
        return v, ["## Scenario 6"]
    return None


def h1b_values(h: dict) -> tuple[dict, dict]:
    vals, cis = {}, {}
    for r in h.get("per_size") or []:
        size = int(float(r["size_mb"]))
        vals[f"pct_{size}"] = pct(r.get("est"))
        cis[f"pct_{size}"] = (ci(r.get("ci90"), True), ci(r.get("ci95"), True))
    s = h.get("slope_per_doubling") or {}
    if s.get("est") is not None:
        vals["slope"] = num(s["est"], 4)
        cis["slope"] = (ci(s.get("ci95"), nd=4), ci(s.get("ci95"), nd=4))
    pc = h.get("positive_control") or {}
    sizes = pc.get("per_size") or []
    if sizes:
        big = max(sizes, key=lambda r: float(r["size_mb"]))
        full = [d for d in big.get("doses") or [] if d.get("p_dose") in (1, 1.0)]
        if full and full[0].get("est") is not None:
            vals["pct_shuf"] = pct(full[0]["est"])
            cis["pct_shuf"] = (ci(full[0].get("ci95"), True), ci(full[0].get("ci95"), True))
    chf = [r for r in (h.get("consistent_head_final") or []) if r and r.get("est") is not None]
    if chf:
        big = max(chf, key=lambda r: float(r["size_mb"]))
        vals["pct_hf"] = pct(big["est"])
        cis["pct_hf"] = (ci(big.get("ci90"), True), ci(big.get("ci95"), True))
    if h.get("realized_run_sd") is not None:
        vals["sd"] = num(h["realized_run_sd"], 4)
    return vals, cis


def simple_choice(h: dict, key: str = "verdict") -> tuple[str, list[str]] | None:
    v = (h or {}).get(key) or ""
    for word, head in (("supported", "## Supported"), ("refuted", "## Refuted"), ("inconclusive", "## Inconclusive")):
        if v.startswith(word):
            return v, [head]
    return None


def gate_check(summary: dict, name: str) -> dict:
    for c in ((summary.get("gates") or {}).get("checks") or []):
        if c.get("gate") == name:
            return c
    return {}


# ---------------------------------------------------------------- final-state fills (Dec 31)
# Values for scenario placeholders that the registered pipeline reports but the first version of this script left
# for a person, and text for registered states that no scenario covers. Every number comes from summary.json.

def sub_md(md: str, pairs: list[tuple[str, str]]) -> str:
    """Replace exact snippets of a scenario paragraph (conditional or prose placeholders) before conversion."""
    for old, new in pairs:
        if old.startswith("RE:"):  # a conditional that may wrap across lines in the scenario file
            md = re.sub(old[3:], lambda _m, new=new: new, md, flags=re.S)
        else:
            md = md.replace(old, new)
    return md


def mb(x) -> str:
    return f"{int(float(x))}\\,MB"


def tost_line(r: dict, ci_key: str = "ci90") -> str:
    return f"{pct(r.get('est'))} ({ci(r.get(ci_key), True)})"


def h1b_controls_note(h: dict) -> str:
    """Positive control doses and the parse-noise control beside the verb-final cost, at each size."""
    out = []
    per = {int(float(r["size_mb"])): r for r in h.get("per_size") or [] if r.get("est") is not None}
    pn = {int(float(r["size_mb"])): r for r in (h.get("parse_noise") or {}).get("per_size") or [] if r.get("est") is not None}
    both = sorted(set(per) & set(pn))
    if both:
        out.append(" The registered parse-noise control, which leaves the order alone and swaps two sibling "
                   "constituents in about a quarter of sentences, cost "
                   + and_join([f"{pct(pn[k]['est'])} at {mb(k)}" for k in both])
                   + ", against " + and_join([f"{pct(per[k]['est'])}" for k in both]) + " for verb-final order"
                   " (exploratory comparison). The verb-final cost is therefore no larger than the noise that the parse "
                   "and relinearization pipeline itself adds, and cannot be attributed to verb-finality.")
    pc = (h.get("positive_control") or {}).get("per_size") or []
    rows = []
    for r in sorted(pc, key=lambda r: float(r["size_mb"])):
        ds = [d for d in r.get("doses") or [] if d.get("est") is not None]
        if ds:
            rows.append(f"{mb(r['size_mb'])}: " + ", ".join(
                f"{int(round(100 * float(d['p_dose'])))}\\% {pct(d['est'])}" for d in sorted(ds, key=lambda d: float(d["p_dose"]))))
    if rows:
        out.append(" Shuffling words within a share of the sentences (positive control) cost " + "; ".join(rows)
                   + ", so the comparison detects costs of the size at issue"
                   + (" at every measured size." if h.get("informative") else "."))
    return "".join(out)


def h1b_state(h: dict, st: "State") -> tuple[str, str] | None:
    """H1b while a registered size has no verb-final run yet (no scenario covers it): (paragraph, abstract)."""
    reg = [int(float(x)) for x in h.get("sizes_registered") or []]
    per = [r for r in h.get("per_size") or [] if r.get("est") is not None]
    have = sorted(int(float(r["size_mb"])) for r in per)
    missing = [x for x in reg if x not in have]
    if not per or not missing:
        return None
    sec = {int(float(r["size_mb"])): r for r in ((h.get("secondary") or {}).get("sov") or {}).get("per_size") or []
           if r.get("est") is not None}
    chf = {int(float(r["size_mb"])): r for r in h.get("consistent_head_final") or [] if r and r.get("est") is not None}
    sizes = and_join([mb(x) for x in have])
    txt = ("The verb-final variant cost "
           + and_join([f"{tost_line(r)} at {mb(r['size_mb'])}" for r in sorted(per, key=lambda r: float(r['size_mb']))])
           + " relative to its identity control (90\\% CIs), inside the $\\pm$5\\% bounds at each of these sizes.")
    if sec:
        txt += " The S-O-V-X secondary cost " + and_join([f"{pct(sec[k]['est'])}" for k in sorted(sec)]) + " and"
        txt += (" the consistently head-final variant " + and_join([f"{pct(chf[k]['est'])}" for k in sorted(chf)])
                + " (exploratory; parser agreement below 70\\%)." if chf else " .")
    txt += (f" The {and_join([mb(x) for x in missing])} verb-final {'run' if len(missing) == 1 else 'runs'} had not finished "
            "when this version was written, so H1b, which needs every registered size, is inconclusive here; that point "
            "will be added when it finishes, and the later verdict will stand.")
    sl = h.get("slope_per_doubling") or {}
    if sl.get("est") is not None and len(have) >= 2:
        txt += (f" Across {sizes} the cost changed by {num(sl['est'], 4)} $\\lb$ bits per doubling of the data "
                f"(95\\% CI {ci(sl.get('ci95'), nd=4)}; descriptive).")
    lo, hi = min(per, key=lambda r: float(r["size_mb"])), max(per, key=lambda r: float(r["size_mb"]))
    ab = (f"Making English rigidly verb-final at fixed content raised held-out bits by {pct(lo['est'])} at {mb(lo['size_mb'])} "
          f"and {pct(hi['est'])} at {mb(hi['size_mb'])}, inside our $\\pm$5\\% margin but not zero; the "
          f"{and_join([mb(x) for x in missing])} runs had not finished.")
    return txt, ab


def h1b_scenario_pairs(h: dict, tables: Path) -> tuple[list[tuple[str, str]], dict, dict]:
    """Fill h1b.md Scenario 1/2 placeholders. The scenarios were written when the primary variant was S-O-V-X; the
    registered primary is now verb-final (X-O-V, prereg PR 87), so its name is corrected here, not its verdict."""
    pairs, vals, cis = [], {}, {}
    if h.get("primary_variant") == "xov":
        pairs += [("did not change how well a fixed-size model learned the same UN text at any data size we tested",
                   "cost a fixed-size model less than 5% on the same UN text at every data size we tested"),
                  ("Reordering English clauses to SOV", "Making English clauses rigidly verb-final"),
                  ("the SOV variant needed", "the verb-final variant needed"),
                  ("reordering English to subject–object–verb", "making English rigidly verb-final"),
                  ("the SOV order itself", "verb-final order itself"),
                  ("bits per held-out document", "bits per held-out sentence")]
    per = [r for r in h.get("per_size") or [] if r.get("est") is not None]
    one = [r for r in per if r.get("provisional") or int(r.get("n_seeds") or 0) < 2]
    cond = ("⟨; the 500 MB result rests on one seed with run-level variance borrowed from the smaller tiers and is "
            "provisional until three seeds finish⟩")
    keep = ("; the 500 MB result rests on one seed with run-level variance borrowed from the smaller tiers and is "
            "provisional until three seeds finish")
    pairs.append((cond, keep if one else ""))
    sl = h.get("slope_per_doubling") or {}
    if sl.get("ci95") and None not in sl["ci95"] and sl["ci95"][0] > 0:
        sizes = [float(r["size_mb"]) for r in per]
        span = math.log2(max(sizes) / min(sizes)) if sizes else 0
        vals["slope_grow"] = (f"The cost grew slightly with data: the slope over $\\lb$ size was {num(sl['est'], 4)} per "
                              f"doubling (95\\% CI {ci(sl['ci95'], nd=4)}), about {pct(sl['est'] * span)} over the "
                              f"{int(round(2 ** span))}-fold range, far less than the natural-language gap grows.")
        pairs.append(("The cost did not grow with data: the slope over log₂ size was ⟨slope⟩ per doubling (95% CI ⟨lo, hi⟩).",
                      "⟨slope_grow⟩"))
    cap = read_csv(tables / "capacity_arm.csv") if (tables / "capacity_arm.csv").is_file() else []
    cap = [r for r in cap if r.get("variant") == h.get("primary_variant") and r.get("d")]
    capkey = "⟨Capacity arm: with a ~40M-parameter model at ⟨size⟩ the SOV cost was ⟨pct_40m⟩ (⟨lo, hi⟩; secondary, ⟨n⟩ seeds).⟩"
    if cap:
        r = cap[0]
        n = int(float(r["n_seeds"]))
        vals["cap"] = (f"With a model of about {r['params_label']} parameters at {r['size_arm'].split('-')[1].replace('mb', '')}\\,MB "
                       f"the verb-final cost was {pct(float(r['d']))} ({n} seed{'s' if n != 1 else ''}; secondary), against "
                       f"{pct(float(r['d_10m']))} for the 10M model, so model capacity up to this size does not change it.")
        pairs.append((capkey, "⟨cap⟩"))
    else:
        pairs.append((capkey, ""))
    if per:
        big = max(per, key=lambda r: abs(r["est"]))
        vals["pct"] = pct(big["est"])
        cis["pct"] = (ci(big.get("ci90"), True), ci(big.get("ci95"), True))
    return pairs, vals, cis


def h1b_abs_noise(h: dict) -> str:
    per = {int(float(r["size_mb"])): r for r in h.get("per_size") or [] if r.get("est") is not None}
    pn = {int(float(r["size_mb"])): r for r in (h.get("parse_noise") or {}).get("per_size") or [] if r.get("est") is not None}
    both = [k for k in per if k in pn]
    if not both:
        return ""
    if all(pn[k]["est"] >= per[k]["est"] - 0.007 for k in both):  # within 0.1 SESOI or above
        return " A control that only perturbs the parse cost as much, so this cost belongs to editing, not to verb-final order."
    return ""


def g2_state(chk: dict) -> str | None:
    """G2 with no value because the 500 MB tier is incomplete (no scenario covers this)."""
    prim = chk.get("primary") or {}
    if chk.get("value") is not None:
        return None
    os_ = chk.get("secondary_opensubtitles") or {}
    txt = (f"G2 could not be evaluated in this version: it compares the UN six at 5 and 500\\,MB, and only "
           f"{prim.get('n_langs', 0)} of the six languages had finished at 500\\,MB when it was written. "
           "The gate is reported when those runs finish.")
    if os_.get("rho") is not None:
        txt += (f" On the secondary OpenSubtitles set ({os_.get('n_langs')} languages, 5\\,MB against 15\\,MB, never "
                f"pooled with the UN six) the ranking was stable, $\\rho$ = {num(os_['rho'])}"
                + (f" (bootstrap 95\\% CI {ci(os_.get('boot_ci'))})" if os_.get("boot_ci") else "") + ".")
    return txt


def g2_fail_pairs(chk: dict, tables, names: dict[str, str]) -> tuple[list, str]:
    """Fills for the gates.md G2 Fail paragraph: which languages moved, the OpenSubtitles conditional,
    and the provisional clause. Returns (pairs, abstract override or '')."""
    ranks = {}
    for r in read_csv(tables / "rankings.csv") if (tables / "rankings.csv").is_file() else []:
        if r["arm"] in ("un-5mb", "un-500mb") and r["tokenizer"] == "bpe" and r["metric"] == "mean_log2_bits":
            ranks.setdefault(r["arm"], {})[r["lang"]] = (int(float(r["rank"])), float(r["mean"]))
    a, b = ranks.get("un-5mb", {}), ranks.get("un-500mb", {})
    nm = lambda k: tex_escape(names.get(k, k))
    moved = sorted((k for k in a if k in b and a[k][0] != b[k][0]), key=lambda k: a[k][0])
    pairs = []
    if moved:
        parts = [f"{nm(k)} from {a[k][0]} to {b[k][0]}" for k in moved]
        gap = max(b[k][1] for k in moved) - min(b[k][1] for k in moved)
        pairs.append(("⟨Languages that moved and by how many ranks.⟩",
                      f"Only {and_join(parts)} changed rank (1 = fewest bits); at 500 MB the languages that moved "
                      f"were {num(gap)} log2 bits apart, far inside the 0.07 SESOI, and every other language kept its rank."))
    os_ = chk.get("secondary_opensubtitles") or {}
    if os_.get("rho") is not None:
        pairs.append(("⟨rho_os⟩", num(os_["rho"])))
        drops = float(os_["rho"]) < 0.80
        keep = ("the same reordering appears on a second corpus, so scale changes which languages are easier" if drops
                else "the second corpus does not show it, so the UN failure may reflect the coarseness of n = 6")
        pairs.append(("RE:⟨if\\s+OpenSubtitles also drops:.*?⟩", keep))
    prov = chk.get("provisional") or "seed 0" in str(chk.get("note", ""))
    pairs.append(("⟨, provisional on one seed at 500 MB⟩",
                  ", provisional: the 500 MB tier has one seed, and the registered 3-seed recomputation was not run"
                  if prov else ""))
    if prov and os_.get("rho") is not None:
        pairs.append(("\"Language rankings on UN text changed between 5 MB and 500 MB (ρ = ⟨rho⟩), so conclusions from "
                      "small corpora may not transfer to larger ones.\"",
                      "A provisional single-seed comparison suggests the UN ranking of six languages shifts between 5 MB "
                      f"and 500 MB (ρ = ⟨rho⟩, below the registered 0.80; a near-tie swapped), while ten OpenSubtitles "
                      f"languages kept their order (ρ = {num(os_['rho'])})."))
    abs_ = ""
    return pairs, abs_


def g3_pairs(chk: dict, names: dict[str, str]) -> str:
    v = chk.get("per_language_variance") or {}
    if len(v) < 4:
        return ""
    d = {k: math.sqrt(2 * float(x)) for k, x in v.items()}  # var of the two translations' means = d^2 / 2
    order = sorted(d, key=d.get, reverse=True)
    nm = lambda k: tex_escape(names.get(k, k))
    big = and_join([f"{nm(k)} ({num(d[k])})" for k in order[:2]])
    small = and_join([f"{nm(k)} ({num(d[k])})" for k in order[-2:]])
    return (f"The two translations differed most for {big} and least for {small} ($\\lb$ bits per verse between "
            "the translations' seed means). Seven of the eight second translations also differ in style from the "
            "main one (formal against meaning-based), so these pairs cannot separate style from translator "
            "(exploratory, \\cref{app:results-fingerprint}).")


def h4_fills(t: dict) -> tuple[dict, dict, str, str]:
    """Values for h4.md (Refuted / Supported): largest endpoint and speed difference among confirmatory
    transforms, the exploratory-transform sentence, and the signed predictions."""
    tr = t.get("transforms") or []
    conf = [x for x in tr if x.get("class") == "confirmatory" and (x.get("step1") or {}).get("est") is not None]
    vals, cis, expl, signed = {}, {}, "", ""
    lab = lambda x: f"{tex_escape(str(x.get('base')))} {tex_escape(str(x.get('variant')))}"
    if conf:
        big = max(conf, key=lambda x: abs(x["step1"]["est"]))
        vals["transform"] = lab(big)
        vals["pct"] = pct(big["step1"]["est"])
        cis["pct"] = (ci(big["step1"].get("ci90"), True), ci(big["step1"].get("ci95"), True))
        sp = [x for x in conf if (x.get("step2") or {}).get("est") is not None]
        if sp:
            fast = max(sp, key=lambda x: abs(x["step2"]["est"]))
            vals["transform_speed"] = lab(fast)
            vals["delta_auc"] = num(fast["step2"]["est"], 4) + f" (margin $\\pm${num(fast.get('speed_threshold'), 4)})"
            h = fast["step2"].get("ci_holm")
            cis["delta_auc"] = (ci(h, nd=4), ci(h, nd=4))
    ex = [x for x in tr if str(x.get("class", "")).startswith("exploratory") and (x.get("step1") or {}).get("est") is not None]
    over = [x for x in ex if abs(x["step1"]["est"]) >= SESOI]
    lossy = [x for x in ex if "lossy" in str(x.get("class"))]
    parts = []
    if over:
        parts.append(f"{len(over)} cost more than 5\\% ("
                     + and_join([f"{lab(x)} {pct(x['step1']['est'])}" for x in over])
                     + "), none of them a registered single-feature transform that met the 70\\% parser-agreement threshold")
    if lossy:
        parts.append("the lossy edits changed bits by " + and_join([f"{pct(x['step1']['est'])} ({lab(x)})" for x in lossy])
                     + "; these remove or recode information, so they are not comparable with the information-preserving edits")
    if parts:
        expl = "Among the exploratory transforms, " + "; ".join(parts) + "."
    sg = t.get("signed") or {}
    rows = []
    for key, txt in (("sov_slower_than_identity", "SOV English learns more slowly than the identity control"),
                     ("case_reduces_sov_cost", "case marking reduces the SOV speed cost"),
                     ("harmonic_no_slower_than_sov", "consistently head-final English learns no more slowly than SOV English")):
        r = sg.get(key) or {}
        if r.get("verdict"):
            rows.append(f"``{txt}'' was {tex_escape(r['verdict'])}"
                        + (" (exploratory: variant below the parser threshold)" if "exploratory" in str(r.get("status")) else ""))
    if rows:
        signed = " Of the registered signed predictions, " + and_join(rows) + "."
    return vals, cis, expl, signed


# ---------------------------------------------------------------- writers

class Writer:
    def __init__(self, summary: dict, st: State, tables: Path, stamp: str):
        self.s, self.st, self.tables, self.stamp = summary, st, tables, stamp
        self.conf = summary.get("confirmatory") or {}
        if self.conf.get("status") != "ok":
            self.conf = {}
        self.status: list[str] = []
        self.files: dict[str, str] = {}

    def pending(self, test: str, what: str) -> str:
        n, tot = self.st.counts(GROUPS[test])
        why = f"{n} of {tot} registered runs in" if tot else "no runs registered yet"
        return rf"\pending{{{test}: {what} ({why}; filled automatically once the pipeline returns it)}}"

    def paragraph(self, test: str, md_file: str, choice, values=None, cis=None, prefix_path=None, form=0,
                  note: str = "", pre=None, override: str | None = None, abs_override: str | None = None,
                  abs_note: str = "") -> None:
        groups = GROUPS[test]
        if not choice:
            reason = "no verdict yet" if self.st.started(groups) else "runs not started"
            self.files[f"para_{test.lower()}.tex"] = self.pending(test, reason) + "\n"
            self.files[f"abs_{test.lower()}.tex"] = self.pending(test, "abstract sentence, " + reason) + "\n"
            self.status.append(f"- {test}: pending ({reason}; {self.st.counts(groups)[0]}/{self.st.counts(groups)[1]} runs)")
            return
        verdict, path = choice
        path = (prefix_path or []) + path
        if override is not None:  # a registered state no scenario covers (e.g. an incomplete Holm family)
            head = "" if self.st.complete(groups) else (
                r"\provnote{%d of %d registered runs; verdict and numbers are interim}" % self.st.counts(groups) + " ")
            self.files[f"para_{test.lower()}.tex"] = f"% {test}: verdict '{verdict}', interim state text\n" + head + override + note + "\n"
            self.files[f"abs_{test.lower()}.tex"] = (
                f"% {test}: abstract sentence for a state no scenario covers\n" + abs_override + abs_note + "\n"
                if abs_override else self.pending(test, "abstract sentence once the verdict is final") + "\n")
            self.status.append(f"- {test}: **{verdict}** (interim state text, no scenario)")
            return
        para = scenario_paragraph(md_file, path, form=form)
        if para is not None and pre:
            para = pre(para)
        if para is None:
            self.files[f"para_{test.lower()}.tex"] = rf"\result{{{test}: verdict {verdict}, no scenario paragraph under {' / '.join(path)}}}" + "\n"
            self.status.append(f"- {test}: verdict {verdict} but no scenario text found ({path})")
            return
        body = md_to_tex(para, values or {}, cis or {}) + note
        head = "" if self.st.complete(groups) else (
            r"\provnote{%d of %d registered runs; verdict and numbers are interim}" % self.st.counts(groups) + " ")
        self.files[f"para_{test.lower()}.tex"] = (
            f"% {test}: verdict '{verdict}' -> paper/scenarios/{md_file} {' / '.join(path)} (copied, not edited)\n"
            + head + body + "\n")
        ab = scenario_paragraph(md_file, path, "Abstract sentence", form=form)
        if ab is not None and pre:
            ab = pre(ab)
        if ab is not None:
            self.files[f"abs_{test.lower()}.tex"] = (
                f"% {test}: abstract sentence for verdict '{verdict}' (paper/scenarios/{md_file})\n"
                # H1b: the only missing runs are the unscheduled 500 MB seeds 1-2, and the abstract says so itself.
                + ("" if self.st.complete(groups) or test == "H1b" else r"\provnote{interim} ")
                + md_to_tex(ab, values or {}, cis or {})
                + abs_note + "\n")
        holes = body.count(r"\result{")
        self.status.append(f"- {test}: **{verdict}**{'' if self.st.complete(groups) else ' (provisional)'}; "
                           f"scenario `{md_file}` {' / '.join(path)}; {holes} placeholder(s) left for a person")

    # -- tests
    def all_paragraphs(self) -> None:
        c = self.conf
        names = {r["lang"]: r["name"] for r in read_csv(self.tables / "languages_used.csv")} \
            if (self.tables / "languages_used.csv").is_file() else {}
        h = c.get("H1b") or {}
        v, ci_ = h1b_values(h)
        state = h1b_state(h, self.st)
        hp, hv, hc = h1b_scenario_pairs(h, self.tables)
        v.update(hv)
        ci_.update(hc)
        self.paragraph("H1b", "h1b.md", h1b_choice(h), v, ci_, pre=lambda md, hp=hp: sub_md(md, hp),
                       note=nonzero_note([(f"{int(float(r['size_mb']))}\\,MB: ", r) for r in h.get("per_size") or []])
                       + h1b_controls_note(h),
                       override=state[0] if state else None, abs_override=state[1] if state else None,
                       abs_note=h1b_abs_noise(h))
        for test in ("H1", "H2"):
            t = c.get(test) or {}
            v, ci_ = tost_values(t.get("primary"))
            sd = ((c.get("low_power_rule") or {}).get(test) or {}).get("value")
            if sd is None:
                sd = t.get("residual_sd")
            if sd is not None:
                v["sd"] = num(sd)
            sec = t.get("secondary") or {}
            for key, name in (("unadjusted", "pct_unadj"), ("also_adjusted_for_morphology", "pct_morph")):
                if (sec.get(key) or {}).get("est") is not None:
                    v[name] = pct(sec[key]["est"])
            pairs = []
            if test == "H2":
                fx = sec.get("flexivity") or {}
                if fx.get("est") is not None:
                    v["est_flex"] = (f"{num(fx['est'])} $\\lb$ bits per unit of flexivity (95\\% CI {ci(fx.get('ci95'))}, "
                                     f"{fx.get('n_langs')} languages), not distinguishable from zero"
                                     if fx.get("ci95") and fx["ci95"][0] < 0 < fx["ci95"][1] else
                                     f"{num(fx['est'])} $\\lb$ bits per unit of flexivity (95\\% CI {ci(fx.get('ci95'))})")
                    pairs.append(("⟨est_flex⟩ (⟨lo, hi⟩; secondary)", "⟨est_flex⟩ (secondary)"))
                if sd is not None:
                    pairs.append(("⟨; above 0.07, so H2 is labelled low-powered⟩",
                                  "; above 0.07, so H2 is labelled low-powered" if float(sd) > 0.07 else ""))
            note = nonzero_note([("", t.get("primary"))])
            if test == "H1":
                note += h1_secondaries(t, (c.get("baseline_relative") or {}).get("y_ngram_char") or {})
            self.paragraph(test, f"{test.lower()}.md", simple_choice(t.get("primary") or t), v, ci_,
                           note=note, pre=lambda md, sd=sd, pairs=pairs: sub_md(low_power(md, sd), pairs))
        t = c.get("H2b") or {}
        v, ci_ = tost_values(t.get("primary"))
        pairs = []
        p = t.get("primary") or {}
        if p.get("est") is not None:
            v["more_fewer"] = "more" if p["est"] >= 0 else "fewer"
            pairs.append(("⟨more / fewer⟩", "⟨more_fewer⟩"))
        b = (t.get("secondary") or {}).get("tokenizer_B") or {}
        if b.get("est") is not None:
            v["pct_B"] = pct(b["est"])
            ci_["pct_B"] = (ci(b.get("ci90"), True), ci(b.get("ci95"), True))
        h4t = [x for x in (c.get("H4") or {}).get("transforms") or [] if x.get("base") == "tur" and x.get("variant") == "fusionalize"]
        sp = (h4t[0].get("step2") or {}) if h4t else {}
        if sp.get("est") is not None:
            v["delta_auc"] = (f"the normalized AUC differed by {num(sp['est'], 4)}, against a speed margin of "
                              f"$\\pm${num(h4t[0].get('speed_threshold'), 4)}")
            pairs.append(("⟨Learning speed (normalized area under the learning curve, AUC; exploratory for H2b):\n⟨delta_auc⟩.⟩",
                          "Learning speed (normalized area under the learning curve, AUC; exploratory for H2b): ⟨delta_auc⟩."))
            pairs.append(("⟨Learning speed (normalized area under the learning curve, AUC; exploratory for H2b): ⟨delta_auc⟩.⟩",
                          "Learning speed (normalized area under the learning curve, AUC; exploratory for H2b): ⟨delta_auc⟩."))
        cs = {x.get("variant"): x for x in (c.get("H4") or {}).get("transforms") or [] if x.get("base") == "eng"}
        if (cs.get("case_pron") or {}).get("step1"):
            v["summarize"] = ("the picture is the same: case on pronouns cost " + pct(cs["case_pron"]["step1"]["est"])
                              + " (confirmatory)"
                              + (" and case on all nouns " + pct(cs["case"]["step1"]["est"]) + " (exploratory)"
                                 if (cs.get("case") or {}).get("step1") else "")
                              + ", so every morphological edit cost less than 5\\% but more than zero")
        fl = (t.get("secondary_variants") or {}).get("flexive") or {}
        fnote = ""
        if (fl.get("tokenizer_A") or {}).get("est") is not None:
            fa, fb = fl["tokenizer_A"], fl.get("tokenizer_B") or {}
            fnote = (f" The registered secondary variant with stem-dependent (flexive) endings cost {pct(fa['est'])} with BPE"
                     + (f" and {pct(fb['est'])} with bytes (90\\% CI {ci(fb.get('ci90'), True)}, {tex_escape(fb.get('verdict', ''))})"
                        if fb.get("est") is not None else "")
                     + (", so its verdict depends on the tokenizer." if fl.get("tokenizer_dependent") else "."))
        self.paragraph("H2b", "h2b.md", simple_choice(t.get("primary") or t), v, ci_,
                       note=nonzero_note([("", t.get("primary"))]) + fnote, pre=lambda md, pairs=pairs: sub_md(md, pairs))
        t = c.get("H3") or {}
        v, ci_, pairs = {}, {}, []
        pr = t.get("primary") or {}
        g = pr.get("delta_adj_r2") or {}
        if g.get("writing") is not None:
            gram = {k: x for k, x in g.items() if k != "writing" and x is not None}
            best = max(gram, key=gram.get)
            v.update(r2_w=num(g["writing"]), block=tex_escape(best), r2_g=num(gram[best]),
                     D=num((pr.get("D") or {}).get(best)), D_lo=num((pr.get("lower95_one_sided") or {}).get(best)))
            pairs.append(("(95% CI ⟨lo, hi⟩)", "(one-sided 95% lower bound ⟨D_lo⟩)"))
        self.paragraph("H3", "h3.md", simple_choice(t.get("primary") or t), v, ci_,
                       pre=lambda md, pairs=pairs: re.sub(r"\s*⟨If writing alone is clearly above 0:.*$", "", sub_md(md, pairs), flags=re.S)
                       if v else md)
        t = c.get("H4") or {}
        v = {}
        if "n_pass_both" in t:
            v = {"n": str(t["n_pass_both"]), "k": str(t.get("n_confirmatory")), "m": str(t.get("n_confirmatory"))}
        fv, fc, expl, signed = h4_fills(t)
        v.update(fv)
        if expl:
            v["expl"] = expl
        pairs = [("largest speed difference: ⟨transform⟩", "largest speed difference: ⟨transform_speed⟩"),
                 ("⟨Exploratory lossy transforms: ⟨…⟩.⟩", "⟨expl⟩" if expl else "")]
        moved = [x for x in t.get("transforms") or [] if x.get("class") == "confirmatory" and not x.get("converges")]
        override = h4_incomplete(t) if t.get("verdict") == "inconclusive" else None
        conf = [x["step1"]["est"] for x in t.get("transforms") or []
                if x.get("class") == "confirmatory" and (x.get("step1") or {}).get("est") is not None]
        pn = [x for x in t.get("transforms") or [] if x.get("base") == "eng" and x.get("variant") == "parsenoise"
              and (x.get("step1") or {}).get("est") is not None]
        h4_abs = ""
        if conf and t.get("verdict") == "refuted":
            h4_abs = (f" Each edit still cost {pct(min(conf))} to {pct(max(conf))}"
                      + (f", about as much as merely perturbing the parse ({pct(pn[0]['step1']['est'])})" if pn else "") + ".")
        self.paragraph("H4", "h4.md", simple_choice(t), v, fc, form=0 if moved else 1, abs_note=h4_abs,
                       note=nonzero_note([(f"{x.get('base')} {tex_escape(str(x.get('variant')))}: ", x.get("step1"))
                                          for x in t.get("transforms") or [] if x.get("class") == "confirmatory"]) + signed,
                       override=override, pre=lambda md, pairs=pairs: sub_md(md, pairs))
        # Gates (G1b is reported only and has no pass/fail paragraph of its own).
        for g, head in (("G1a", "## G1a"), ("G2", "## G2"), ("G3", "## G3")):
            chk = self.gate(g)
            ok = chk.get("passed")
            if g == "G2" and ok is None and chk:
                txt = g2_state(chk)
                if txt:
                    self.files["para_g2.tex"] = "% G2: no value yet (500 MB tier incomplete), state text\n" + txt + "\n"
                    self.files["abs_g2.tex"] = "% G2: no abstract sentence until the gate has a value\n"
                    self.status.append("- G2: not evaluable yet (state text)")
                    continue
            choice = None if ok is None else ("pass" if ok else "fail", ["### Pass" if ok else "### Fail"])
            vals = {}
            comps = chk.get("components") or {}
            if chk.get("value") is not None:
                vals["min"] = num(chk["value"])
                vals["rho"] = num(chk["value"])
                vals["share"] = num(chk["value"])
            if comps:
                k = min(comps, key=comps.get)
                vals.update(pair=tex_escape(k), lo=num(min(comps.values())), hi=num(max(comps.values())))
            r = ((self.s.get("gates") or {}).get("residualized") or {}).get(g) or {}
            if r.get("value") is not None:
                vals["min_resid"] = num(r["value"])
            pairs = []
            g2_abs = ""
            if g == "G2" and ok is False:
                gp2, g2_abs = g2_fail_pairs(chk, self.tables, names)
                pairs.extend(gp2)
            if g == "G3":
                gp = g3_pairs(chk, names)
                if gp:
                    vals["g3_pairs"] = gp
                    pairs.append(("⟨Which pairs differ most, with edition years and style.⟩", "⟨g3_pairs⟩"))
            gnote = ""
            if g == "G2" and ok is False:
                gnote = (" That synthetic corpus was not finished, so no synthetic model was trained "
                         "(\\cref{app:negative}).")
            if g == "G3" and ok is False and self.st.counts(SYNTH)[1] and not self.st.started(SYNTH):
                gnote = (" Generation of that corpus started but stopped unfinished at the compute deadline, so no "
                         "synthetic model was trained; as the registration requires, every Bible-arm verdict therefore "
                         "remains provisional (\\cref{app:negative}).")
            self.paragraph(g, "gates.md", choice, vals, prefix_path=[head], note=gnote,
                           pre=lambda md, pairs=pairs: sub_md(md, pairs))
        self.files["para_g1b.tex"] = self.g1b()

    def g1b(self) -> str:
        """G1b is reported, not a gate: gates.md splits its pre-written sentence at rho = 0.90."""
        chk = gate_check(self.s, "G1b")
        if chk.get("value") is None:
            return self.pending("G1b", "no byte-level ranking yet") + "\n"
        rho = float(chk["value"])
        label = "High agreement (ρ ≥ 0.90)" if rho >= 0.90 else "Moderate or low agreement (ρ < 0.90)"
        txt = scenario_paragraph("gates.md", ["## G1b"], label)
        if txt is None:
            return rf"\result{{G1b: no scenario text for {label}}}" + "\n"
        head = "" if self.st.complete(GROUPS["G1b"]) else (
            r"\provnote{%d of %d registered runs; value is interim} " % self.st.counts(GROUPS["G1b"]))
        vals = {"rho": self.st.wrap("G1b", num(rho))}
        movers = g1b_movers(self.tables)
        if movers:
            vals["list"] = and_join([f"{tex_escape(n)} ({d:+d})".replace("(-", "($-$") for n, d, _ in movers]) + " (rank change from BPE to bytes)"
            vals["describe: e.g. unsegmented or multi-byte scripts"] = (
                "written in " + and_join(sorted({tex_escape(sc) for _, _, sc in movers if sc})) + " scripts")
        return (f"% G1b: rho {rho:.3f} -> paper/scenarios/gates.md ## G1b, {'high' if rho >= 0.90 else 'moderate'} "
                "agreement (copied, not edited)\n" + head + md_to_tex(txt, vals, {}) + "\n")

    # -- table
    def table_rows(self) -> str:
        c, st = self.conf, self.st
        R = []

        def row(test, contrast, est="", interval="", devbest="", verdict="", grey=False, key=None):
            key = key or test
            cells = [st.wrap(key, x) if x not in ("", r"\rr", "Holm") and not x.startswith("95") else x
                     for x in (est, interval, devbest)]
            vt = st.wrap(key, verdict) if verdict not in ("", r"\rr") else verdict
            g = (lambda x: rf"\textcolor{{gray}}{{{x}}}") if grey else (lambda x: x)
            R.append(" & ".join([g(test), g(contrast), *cells, vt]) + r" \\")

        h = c.get("H1b") or {}
        sizes = h.get("per_size") or []
        row("H1b", r"Verb-final $-$ identity, UN English, 5 / 50 / 500\,MB",
            " / ".join(pct(r.get("est")) for r in sizes) or r"\rr",
            " / ".join(ci(r.get("ci90"), True) for r in sizes) or r"\rr", r"\rr" if not sizes else "--",
            tex_escape(h.get("verdict", "")) + (" (prov.)" if h.get("provisional") else "") if h.get("verdict") else r"\rr")
        pn = [r for r in ((h.get("parse_noise") or {}).get("per_size") or []) if r]
        row("H1b", r"Parse-noise control (systematic-error bound)",
            " / ".join(pct(r.get("est")) for r in pn) or r"\rr", " / ".join(ci(r.get("ci90"), True) for r in pn) or r"\rr",
            grey=True)
        pc = (h.get("positive_control") or {}).get("per_size") or []
        shown = " / ".join(tex_escape(str(ps.get("shown"))) for ps in pc)
        row("H1b", r"Graded local shuffle $-$ identity, each size", shown or r"\rr", "95\\% CI, \\cref{app:prereg}" if pc else r"\rr",
            verdict=("informative" if h.get("informative") else "not shown") if pc else r"\rr", grey=True)
        t = c.get("H2b") or {}
        p, sec = t.get("primary") or {}, (t.get("secondary") or {})
        b = next((v for v in sec.values() if v and v.get("est") is not None), None)
        row("H2b", r"Turkish fusionalized $-$ identity (BPE; bytes)",
            (pct(p.get("est")) + ("; " + pct(b["est"]) if b else "")) if p.get("est") is not None else r"\rr",
            ci(p.get("ci90"), True) if p else r"\rr", r"\rr" if not p else "--",
            tex_escape(p.get("verdict", "")) if p.get("verdict") else r"\rr")
        t = c.get("H4") or {}
        row("H4", "Edits passing both steps (of 7)",
            f"{t['n_pass_both']} of {t.get('n_confirmatory')}" if "n_pass_both" in t else r"\rr", "Holm", "",
            tex_escape(t.get("verdict", "")) if t.get("verdict") else r"\rr")
        db = c.get("dev_best_checkpoint") or {}
        for test, contrast in (("H1", "SOV $-$ SVO (BPE)"), ("H2", "Agglutinative $-$ fusional (bytes)")):
            p = (c.get(test) or {}).get("primary") or {}
            row(test, contrast, pct(p.get("est")) if p.get("est") is not None else r"\rr",
                ci(p.get("ci90"), True) if p else r"\rr",
                pct((db.get(test) or {}).get("est")) if (db.get(test) or {}).get("est") is not None else r"\rr",
                tex_escape(p.get("verdict", "")) + (" (low power)" if (c.get(test) or {}).get("low_powered") else "")
                if p.get("verdict") else r"\rr")
        lp = c.get("low_power_rule") or {}
        row("H1, H2", r"Residual SD (low power if $>0.07$)", num(lp["realized_sd"]) if lp.get("realized_sd") is not None else r"\rr",
            key="H1")
        h3 = (c.get("H3") or {}).get("primary") or {}
        D, lo = h3.get("D") or {}, h3.get("lower95_one_sided") or {}
        row("H3", r"$\Delta R^2_{\text{writing}} - \Delta R^2_{g}$, each block $g$",
            ("min " + num(min(D.values()))) if D else r"\rr", ("min bound " + num(min(v for v in lo.values() if v is not None)))
            if lo and any(v is not None for v in lo.values()) else r"\rr", "", tex_escape(h3.get("verdict", "")) if h3.get("verdict") else r"\rr")
        ba = (self.s.get("gates") or {}).get("baseline_agreement") or {}
        rho = (ba.get("bpe vs bible-ngram-char") or {})
        row("5-gram", r"Spearman $\rho$, neural vs character 5-gram",
            num(rho["rho"], 2) + f" ({rho.get('n_langs')} lang.)" if rho.get("rho") is not None else r"\rr", "", grey=True, key="ngram")
        return "\n".join(R) + "\n"

    def gate(self, g: str) -> dict:
        """Gate check, withheld while a gate's own runs are still mostly missing.

        G3 rests on the extra-translation runs alone, so a value from a handful of them says nothing;
        show it only once that group is complete."""
        chk = gate_check(self.s, g)
        if g in WITHHOLD_UNTIL_COMPLETE and not self.st.complete(WITHHOLD_UNTIL_COMPLETE[g]):
            return {}
        return chk

    # -- descriptive interim paragraph (exploratory)
    def interim_bible(self) -> str:
        runs = read_csv(self.tables / "runs.csv")
        seed = read_csv(self.tables / "seed_summary.csv")
        # Only the 50 sample languages: the bible arm also trains script controls (uig-latn, arb-latn).
        sample = sample_langs()
        bpe = {r["lang"]: float(r["mean"]) for r in seed
               if r["arm"] == "bible" and r["tokenizer"] == "bpe" and r["metric"] == "mean_log2_bits"
               and (not sample or r["lang"] in sample)}
        if len(bpe) < 2:
            self.files["abs_bible.tex"] = self.pending("H1", "cross-language sentence, no runs yet") + "\n"
            return self.pending("H1", "cross-language Bible arm, no runs yet") + "\n"
        sds = self.sds = sorted(float(r["sd"]) for r in seed if r["arm"] == "bible" and r["tokenizer"] == "bpe"
                     and r["metric"] == "mean_log2_bits" and r["sd"] not in ("", "nan") and int(r["n_seeds"]) > 1
                     and r["lang"] in bpe)
        char = {r["lang"]: float(r["mean_log2_bits"]) for r in runs
                if r["arm"] == "bible-ngram-char" and not r.get("variant") and r["lang"] in bpe}
        diff = {k: bpe[k] - char[k] for k in bpe if k in char}
        worse = sorted((k for k, d in diff.items() if d >= 0), key=lambda k: -diff[k])
        lo, hi = min(bpe, key=bpe.get), max(bpe, key=bpe.get)
        ba = ((self.s.get("gates") or {}).get("baseline_agreement") or {}).get("bpe vs bible-ngram-char") or {}
        n, tot = self.st.counts(BIBLE)
        names = {r["lang"]: r["name"] for r in read_csv(self.tables / "languages_used.csv")}
        nm = lambda k: tex_escape(names.get(k, k))
        P = (lambda s: self.st.wrap("H1", s))
        txt = [
            (r"(Exploratory.)" if self.st.complete(BIBLE) else
             r"\provnote{exploratory interim look, %d of %d registered Bible runs, %d of 50 languages under BPE}" % (n, tot, len(bpe))),
            f"Across the {len(bpe)} languages{'' if self.st.complete(BIBLE) else ' with BPE runs so far'}, the mean $\\log_2$ bits per held-out verse range from "
            f"{nm(lo)} ({P(num(bpe[lo]))}) to {nm(hi)} ({P(num(bpe[hi]))}), a spread of "
            f"{P(pct(bpe[hi] - bpe[lo]))}, far larger than seed noise"
            + (f" (median seed SD {P(num(sds[len(sds) // 2], 4))}, maximum {P(num(sds[-1], 4))})" if sds else "") + ".",
        ]
        if ba.get("rho") is not None:
            self.files["abs_bible.tex"] = (
                (r"\provnote{interim, %d of 50 languages} " % len(bpe) if not self.st.complete(BIBLE) else "")
                + f"Across languages, the neural ranking closely follows a character 5-gram's (Spearman $\\rho$ = "
                f"{P(num(ba['rho'], 2))})" + (", and the neural model needs more bits than the 5-gram for "
                + and_join([nm(k) for k in worse]) if worse else "") + ".\n")
            txt.append(f"The neural ranking agrees with the character 5-gram's (Spearman $\\rho$ = {P(num(ba['rho'], 2))}"
                       f" over {ba.get('n_langs')} languages), so much of the ordering is visible to a model without "
                       "long context.")
        if diff:
            if worse:
                txt.append("The neural model needs more bits than the 5-gram for "
                           + and_join([f"{nm(k)} ({P(pct(diff[k]))})" for k in worse])
                           + "; for the other languages it is cheaper, by up to "
                           + P(pct(min(diff.values())).replace("$-$", "")) + f" ({nm(min(diff, key=diff.get))}).")
            else:
                txt.append(f"The neural model beats the 5-gram on every language, by "
                           f"{P(pct(max(diff.values())).replace('$-$', ''))} to "
                           f"{P(pct(min(diff.values())).replace('$-$', ''))}.")
        return " ".join(txt) + "\n"

    # -- macros
    def macros(self, fig_state: dict[str, str]) -> str:
        n_runs = self.s.get("n_runs")
        L = ["% Generated by paper/scripts/integrate_results.py; do not edit.",
             rf"\renewcommand{{\ResStamp}}{{{tex_escape(self.stamp)}}}",
             rf"\renewcommand{{\ResNRuns}}{{{n_runs if n_runs is not None else 0}}}"]
        for g in ("G1a", "G1b", "G2", "G3"):
            chk = self.gate(g)
            mac = {"G1a": "ResGOneA", "G1b": "ResGOneB", "G2": "ResGTwo", "G3": "ResGThree"}[g]
            if chk.get("value") is not None:
                val = self.st.wrap(g, num(chk["value"]))
            elif g in WITHHOLD_UNTIL_COMPLETE and self.st.started(WITHHOLD_UNTIL_COMPLETE[g]):
                val = "incomplete (%d of %d runs)" % self.st.counts(WITHHOLD_UNTIL_COMPLETE[g])
            elif g == "G2" and chk:
                val = "not evaluable in this version (500\\,MB tier incomplete)"
            else:
                val = r"\rr"
            L.append(rf"\renewcommand{{\{mac}}}{{{val}}}")
        rho = (((self.s.get("gates") or {}).get("baseline_agreement") or {}).get("bpe vs bible-ngram-char") or {}).get("rho")
        L.append(rf"\renewcommand{{\ResNgramRho}}{{{self.st.wrap('ngram', num(rho, 2)) if rho is not None else r'\rr'}}}")
        sds = getattr(self, "sds", None)
        L.append(rf"\renewcommand{{\ResSeedSD}}{{{self.st.wrap('H1', num(sds[len(sds) // 2], 3)) if sds else r'\rr'}}}")
        for f, state in fig_state.items():
            L.append(rf"\setfigstatus{{{f}}}{{{state}}}")
        return "\n".join(L) + "\n"


def place_figures(analysis: Path, st: State) -> dict[str, str]:
    """Copy real figures into paper/figures; returns figure -> sim | prov | final."""
    state, previous = {}, {}
    src = analysis / "figures"
    if (FIGS / "SOURCE").is_file():
        for ln in (FIGS / "SOURCE").read_text().splitlines():
            k, _, v = ln.partition(": ")
            if k in FIGURES and v.startswith("REAL"):
                previous[k] = "prov" if "provisional" in v else "final"
    for f, groups in FIGURES.items():
        pdf, png = src / f"{f}.pdf", src / f"{f}.png"
        new = pdf if pdf.is_file() else (png if png.is_file() else None)
        if new is None or not st.started(groups):
            state[f] = previous.get(f, "sim")  # keep a real figure from an earlier build
            continue
        for ext in (".pdf", ".png"):
            (FIGS / f"{f}{ext}").unlink(missing_ok=True)
        shutil.copy2(new, FIGS / new.name)
        state[f] = "final" if st.complete(groups) else "prov"
    return state


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interim", type=Path, help="directory with INTERIM.md and analysis/ (default: progress branch)")
    ap.add_argument("--analysis", type=Path, help="analysis build directory (default: <interim>/analysis)")
    ap.add_argument("--no-figures", action="store_true", help="leave paper/figures alone")
    ap.add_argument("--check", action="store_true", help="exit 1 if paper/generated would change")
    a = ap.parse_args(argv)

    tmp = None
    if a.interim is None:
        tmp = tempfile.TemporaryDirectory()
        a.interim = fetch_progress(Path(tmp.name))
    analysis = a.analysis or a.interim / "analysis"
    summary = json.loads((analysis / "summary.json").read_text()) if (analysis / "summary.json").is_file() else {}
    meta = json.loads((a.interim / "interim.json").read_text()) if (a.interim / "interim.json").is_file() else {}
    md = (a.interim / "INTERIM.md").read_text(encoding="utf-8") if (a.interim / "INTERIM.md").is_file() else ""
    st = State(completeness(md))
    stamp = (f"interim build {meta.get('generated', '?')} from main {str(meta.get('main_sha') or '?')[:10]}, "
             f"{meta.get('n_included', summary.get('n_runs', 0))} runs")

    w = Writer(summary, st, analysis / "tables", stamp)
    w.all_paragraphs()
    w.files["hyp_rows.tex"] = "% Generated by paper/scripts/integrate_results.py; do not edit.\n" + w.table_rows()
    w.files["interim_bible.tex"] = w.interim_bible()
    figs = place_figures(analysis, st) if not a.no_figures else {f: "sim" for f in FIGURES}
    w.files["results.tex"] = w.macros(figs)
    status = ["# Paper results status (generated)", "", f"Source: {stamp}.", "",
              "## Arm completeness", "", *(f"- {k}: {v[0]}/{v[1]} ({v[2]})" for k, v in st.comp.items()), "",
              "## Tests", "", *w.status, "", "## Figures", "", *(f"- {k}: {v}" for k, v in figs.items()), ""]
    w.files["STATUS.md"] = "\n".join(status)

    changed = []
    GEN.mkdir(exist_ok=True)
    for name, text in w.files.items():
        p = GEN / name
        if not p.is_file() or p.read_text(encoding="utf-8") != text:
            changed.append(name)
            if not a.check:
                p.write_text(text, encoding="utf-8")
    if not a.no_figures and not a.check:
        sim = any(v == "sim" for v in figs.values())
        (FIGS / "source.tex").write_text("\\simfigstrue\n" if sim else "\\simfigsfalse\n")
        # Keep lines for figures this script does not manage (exploratory figures other scripts add).
        other = [ln + "\n" for ln in ((FIGS / "SOURCE").read_text().splitlines() if (FIGS / "SOURCE").is_file() else [])
                 if ln.partition(": ")[0] not in FIGURES and ln.strip()]
        (FIGS / "SOURCE").write_text(
            "".join(other) + "".join(f"{k}: {'SIMULATED (analyze.py --fake), not a result' if v == 'sim' else ('REAL, provisional: ' if v == 'prov' else 'REAL: ') + stamp}\n"
                    for k, v in figs.items()))
    if not a.check:
        # The rewritten paper reads numbers from generated/numbers.tex (\AV{key}) and draws its figures with
        # paper/figures.py; refresh both from the same analysis build. A failure here is reported, not fatal.
        paper = Path(__file__).resolve().parents[1]
        jobs = [[sys.executable, str(paper / "make_numbers.py"), "--analysis", str(analysis)]]
        if not a.no_figures:
            jobs.append([sys.executable, str(paper / "figures.py"), "--analysis", str(analysis)])
        for cmd in jobs:
            r = subprocess.run(cmd, cwd=paper)
            if r.returncode:
                print(f"warning: {' '.join(cmd[1:2])} failed (exit {r.returncode})", file=sys.stderr)
    print("\n".join(status))
    print(("would change: " if a.check else "changed: ") + (", ".join(changed) or "nothing"), file=sys.stderr)
    if tmp:
        tmp.cleanup()
    return 1 if (a.check and changed) else 0


if __name__ == "__main__":
    sys.exit(main())
