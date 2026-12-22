"""Markdown report of one analysis build."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def _f(x, nd=3):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return "—" if x != x else f"{x:.{nd}f}"
    if isinstance(x, (list, tuple)):
        return "[" + ", ".join(_f(v, nd) for v in x) + "]"
    return str(x)


def _table(rows: list[dict] | pd.DataFrame, nd: int = 3) -> str:
    df = pd.DataFrame(rows) if not isinstance(rows, pd.DataFrame) else rows
    if df.empty:
        return "_(none)_\n"
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(_f(r[c], nd) for c in cols) + " |")
    return "\n".join(out) + "\n"


def _tost_line(name: str, t: dict) -> str:
    if not t or "est" not in t:
        return f"- {name}: {t.get('verdict', 'n/a') if t else 'n/a'}"
    return (f"- {name}: estimate {_f(t['est'])} log2 bits ({_f(t.get('pct_change'), 1)}%), 90% CI {_f(t['ci90'])}, "
            f"95% CI {_f(t['ci95'])}, Satterthwaite df {_f(t['df'], 1)}, TOST p {_f(t.get('p_tost'))} → "
            f"**{t['verdict']}**. Model: {t.get('model_used')}"
            + ("" if t.get("converged", True) else " (did not converge)")
            + (", singular fit" if t.get("singular") else "") + ("; " + t["singular_rule"] if t.get("singular_rule") else "")
            + "." + (_tost_line_inner(t["singular_original_fit"]) if t.get("singular_original_fit") else ""))


def _tost_line_inner(t: dict) -> str:
    """The singular original fit, reported beside the refit that gives the verdict (prereg section 7)."""
    if not t or "est" not in t:
        return " Singular original fit: not estimable."
    return (f" Singular original fit ({t.get('model_used')}): estimate {_f(t['est'])}, 90% CI {_f(t['ci90'])}, "
            f"95% CI {_f(t['ci95'])} → {t['verdict']}.")


WRITING_LABELS = {"plus_grapheme_inventory": "primary block + log2 grapheme inventory",
                  "continuous_block": "log byte premium + log2 grapheme inventory + space separation (no script type)"}


def _names(x) -> list[str]:
    """A list of names from R's JSON: jsonlite's auto_unbox turns a one-element vector into a bare string."""
    if x is None:
        return []
    return [x] if isinstance(x, str) else list(x)


def _robust(r: dict | None) -> list[str]:
    if not r:
        return []
    L = []
    b = r.get("bootstrap_lofo")
    if b:
        w = b.get("wild_cluster") or {}
        wl = (f"wild cluster bootstrap (Rademacher, family level, {w.get('n_families')} families; OLS estimate "
              f"{_f(w.get('estimate_ols'))}, CR1 SE {_f(w.get('se_cr1'))}) 95% CI {_f(w.get('ci95'))}, 90% CI "
              f"{_f(w.get('ci90'))}, WCR p {_f(w.get('p_wild'))} ({w.get('n_boot')} draws, {w.get('boot_failed')} failed)"
              if w else "wild cluster bootstrap not estimable")
        L.append(f"- Robustness, {b['level']}: estimate {_f(b['estimate'])}; {wl}; leave-one-family-out range "
                 f"{_f(b['lofo_range'])}; families that move the result across a bound or zero: "
                 f"{', '.join(_names(b['lofo_flagged'])) or 'none'}.")
    if r.get("without_quality_risk"):
        L.append(_tost_line("Robustness, without the high-risk editions", r["without_quality_risk"]))
    if r.get("without_low_confidence_morphology"):
        L.append(_tost_line("Robustness 5, without low-confidence morphology codings", r["without_low_confidence_morphology"]))
    if r.get("without_not_coded"):
        L.append(_tost_line("Sensitivity, without languages that have any `not coded` feature", r["without_not_coded"]))
    if r.get("without_pre1950_editions"):
        L.append(_tost_line("Robustness, without editions published before 1950", r["without_pre1950_editions"]))
    if r.get("exploratory_without_goldfish_bible"):
        L.append(_tost_line("Exploratory (not registered), without languages whose Goldfish model may have seen Bible text",
                            r["exploratory_without_goldfish_bible"]))
    for key, s in (r.get("writing_block") or {}).items():
        L.append(_tost_line(f"Sensitivity, writing block: {WRITING_LABELS.get(key, key)}", s))
    return L


def _low_power_line(conf: dict, h: str) -> str | None:
    """Registered low-power rule (DEVIATIONS 2026-12-21, section 5 H1, H2)."""
    pw = conf.get("low_power_rule") or {}
    if not pw or h not in conf or "primary" not in conf[h]:
        return None
    sd = (pw.get(h) or {}).get("value")
    lp = bool(pw.get("low_powered"))
    return (f"- Realized writing-adjusted residual SD (language level, as in the power simulation): {_f(sd)} for this "
            f"model; rule value {_f(pw.get('realized_sd'))} vs threshold {_f(pw.get('threshold'), 2)} → "
            + ("**low-powered**: an inconclusive verdict is expected, not evidence; the word-order claim rests on H1b and "
               "the Bible SOV counterfactual, the morphology claim on H2b." if lp else "not low-powered."))


def hypotheses_section(conf: dict) -> list[str]:
    L = ["## Registered hypothesis tests (R, lme4 + lmerTest)\n"]
    if conf.get("status") != "ok":
        L.append(f"**Not run:** {conf.get('status')}. {conf.get('reason', '')}\n")
        if conf.get("stderr"):
            L.append("```\n" + conf["stderr"] + "\n```\n")
        return L
    L.append(f"{conf['r_version']}, lme4 {conf['lme4']}, lmerTest {conf['lmerTest']}. SESOI ±{conf['sesoi']} log2 bits "
             f"(about 5%). Verdicts: supported / refuted / inconclusive, as defined in prereg section 5.\n")
    rows = [dict(hypothesis=h, verdict=conf.get(h, {}).get("verdict", "n/a")
                 + (" (low-powered)" if conf.get(h, {}).get("low_powered") else "")
                 + (" (tokenizer-dependent)" if conf.get(h, {}).get("tokenizer_dependent") else ""))
            for h in ("H1", "H1b", "H2", "H2b", "H3", "H4")]
    L.append(_table(rows))

    h = conf.get("H1", {})
    L.append(f"\n### H1: {h.get('claim', 'word order')}\n")
    if "primary" in h:
        L.append(_tost_line("Primary (SOV − SVO, adjusted for writing system)", h["primary"]))
        if _low_power_line(conf, "H1"):
            L.append(_low_power_line(conf, "H1"))
        L.append(f"- VIF of word order in the primary model: {_f(h.get('vif'), 2)}")
        for k, v in (h.get("secondary") or {}).items():
            L.append(_tost_line(f"Secondary, {k.replace('_', ' ')}", v))
        L += _robust(h.get("robustness"))
    else:
        L.append(f"Not run: {h.get('reason')}")

    L += _h1b_section(conf.get("H1b", {}))

    h = conf.get("H2", {})
    L.append(f"\n### H2: {h.get('claim', 'morphology')}\n")
    if "primary" in h:
        L.append(_tost_line("Primary (agglutinative − fusional, bytes, adjusted for writing system)", h["primary"]))
        if _low_power_line(conf, "H2"):
            L.append(_low_power_line(conf, "H2"))
        sec = h.get("secondary") or {}
        if sec.get("tokenizer_A"):
            L.append(_tost_line("Secondary, tokenizer A", sec["tokenizer_A"]))
        if sec.get("flexivity") and "est" in sec["flexivity"]:
            fx = sec["flexivity"]
            L.append(f"- Secondary, Grambank flexivity ({fx['n_langs']} languages with ≥10 coded features): "
                     f"{_f(fx['est'])} {fx['unit']}, 95% CI {_f(fx['ci95'])}.")
        if sec.get("interaction"):
            i = sec["interaction"]
            L.append(f"- Secondary, morphology × tokenizer: gap under BPE {_f(i['gap_tokenizer_A']['est'])}, change under "
                     f"bytes {_f(i['change_under_bytes']['est'])} (one-sided 95% bound {_f(i['one_sided_95_bound'])}); "
                     f"gap shrinks: **{_f(i['gap_shrinks'])}**. Model: {i.get('model_used')}.")
        L += _robust(h.get("robustness"))
    else:
        L.append(f"Not run: {h.get('reason')}")

    h = conf.get("H2b", {})
    L.append(f"\n### H2b: {h.get('claim', 'Turkish fusionalized vs identity')}\n")
    if "primary" in h:
        L.append(_tost_line(f"Primary (fusionalized − identity, tokenizer A, {h['primary'].get('n_seeds')} seeds)", h["primary"]))
        for k, v in (h.get("secondary") or {}).items():
            if v:
                L.append(_tost_line(f"Secondary, {k.replace('_', ' ')}", v))
        L.append("- Tokenizer A gives the verdict, bytes are reported beside it: "
                 + ("**tokenizer-dependent** (the two verdicts differ)." if h.get("tokenizer_dependent")
                    else "the two verdicts agree or bytes were not run."))
    else:
        L.append(f"Not run: {h.get('reason')}")
    for v, sv in (h.get("secondary_variants") or {}).items():
        if not sv or "tokenizer_A" not in sv:
            L.append(f"- Secondary variant {v}: {(sv or {}).get('verdict', 'not run')}.")
            continue
        L.append(_tost_line(f"Secondary variant {v} − identity, tokenizer A", sv.get("tokenizer_A") or {}))
        if sv.get("tokenizer_B"):
            L.append(_tost_line(f"Secondary variant {v} − identity, tokenizer B", sv["tokenizer_B"]))
        if sv.get("tokenizer_dependent"):
            L.append(f"- Secondary variant {v}: tokenizer-dependent (BPE and byte verdicts differ).")

    h = conf.get("H3", {})
    L.append(f"\n### H3: {h.get('claim', 'writing system')}\n")
    if "primary" in h:
        p = h["primary"]
        gains = ", ".join(f"{k} {_f(v)}" for k, v in p["delta_adj_r2"].items())
        L.append(f"- Gain in adjusted marginal R² over controls: {gains}.")
        L.append("- Intersection–union test: D_g = writing − g for each grammatical block, one-sided 95% lower bound "
                 f"from a language-level bootstrap ({p['n_boot']} draws, {p['boot_failed']} failed, {p['n_langs']} "
                 "languages); supported if every lower bound is above 0, refuted if a Holm-adjusted D_g is below 0.")
        L.append(_table(_h3_rows(p)))
        L.append(f"- Verdict: **{p['verdict']}**.")
        fs = p.get("family_bootstrap_sensitivity")
        if fs:
            L.append(f"- Sensitivity, two-stage family bootstrap ({fs['n_boot']} draws, {fs['boot_failed']} failed): "
                     f"lower bounds {_h3_bounds(fs)} → {fs['verdict']}.")
        L.append("- Blocks: " + "; ".join(f"{k} = {', '.join([v] if isinstance(v, str) else v) or '(none coded)'}"
                                         for k, v in h["blocks"].items()))
        vif = h.get("vif_all_blocks") or {}
        high = {k: v for k, v in vif.items() if v is not None and v > 5}
        L.append(f"- Terms with VIF > 5 in the all-blocks model: {', '.join(f'{k} {_f(v, 1)}' for k, v in high.items()) or 'none'}.")
        if h.get("secondary"):
            s = h["secondary"]["tokenizer_B"]
            L.append(f"- Secondary, tokenizer B: {_h3_short(s)}.")
        for key, lab in (("without_not_coded", "without languages that have any `not coded` feature"),
                         ("without_bible_byte_premium", "without the languages whose byte premium was computed from the Bible"),
                         ("without_pre1950_editions", "without editions published before 1950"),
                         ("exploratory_without_goldfish_bible", "exploratory, without languages whose Goldfish model may have seen Bible text")):
            s = (h.get("robustness") or {}).get(key)
            if s:
                L.append(f"- Sensitivity, {lab} ({s['n_langs']} languages): {_h3_short(s)}.")
        for key, s in ((h.get("robustness") or {}).get("writing_block") or {}).items():
            L.append(f"- Sensitivity, writing block: {WRITING_LABELS.get(key, key)}: {_h3_short(s)}.")
    else:
        L.append(f"Not run: {h.get('reason')}")

    nat = conf.get("exploratory_naturalness") or {}
    if nat:
        L.append("\n### Exploratory (not registered): naturalness adjustment\n")
        g = nat.get("gap_by_exposure") or {}
        L.append("Goldfish naturalness gap (bits per byte on Bible text minus web text) added as a control. Mean gap "
                 + ", ".join(f"{'possible Bible exposure' if str(k) == '1' else 'no exposure'} {_f(v)}" for k, v in g.items())
                 + ".")
        for key, lab in (("with_exposure_interaction", "gap + exposure indicator + interaction"),
                         ("without_exposed", "gap only, without the languages whose Goldfish data may include Bible text")):
            o = nat.get(key) or {}
            L.append(f"- {lab} ({o.get('n_langs')} languages):")
            if o.get("H1"):
                L.append("  " + _tost_line("H1 SOV − SVO", o["H1"]))
            if o.get("H2"):
                L.append("  " + _tost_line("H2 agglutinative − fusional", o["H2"]))
            if o.get("H3") and o["H3"].get("D"):
                L.append(f"  - H3: {_h3_short(o['H3'])}")

    h = conf.get("H4", {})
    L.append(f"\n### H4: {h.get('claim', 'counterfactual speed')}\n")
    if "transforms" in h:
        rows = []
        for t in h["transforms"]:
            s1, s2 = t.get("step1", {}), t.get("step2") or {}
            rows.append(dict(base=t["base"], transform=t["variant"], cls=t["class"], final_diff=s1.get("est"),
                             ci90=s1.get("ci90"), converges=t["converges"], auc_diff=s2.get("est"),
                             speed_sesoi=t.get("speed_threshold"), p_holm=s2.get("p_holm"), ci_holm=s2.get("ci_holm"),
                             speed_effect=t.get("speed_effect")))
        L.append(_table(rows))
        L.append(f"\n{h['n_pass_both']} of {h['n_confirmatory']} confirmatory transforms converge and change speed "
                 f"→ **{h['verdict']}**. Speed SESOI: {h.get('speed_sesoi', '')}. Step 2 is tested only for transforms "
                 "that pass step 1; exploratory transforms show unadjusted values. The forest plot (fig5) is the main "
                 "H4 result; this existence verdict is secondary to it.")
        sg = h.get("signed") or {}
        if sg:
            L.append("\nSigned predictions (one-sided, same speed SESOI):\n")
            L.append(_table([dict(prediction=v.get("claim", k), status=v.get("status"), auc_diff=v.get("est"), one_sided_bound=v.get("bound95_one_sided"),
                                  threshold=v.get("threshold"), verdict=v.get("verdict")) for k, v in sg.items()]))
        L.append("Both steps use (1|verse) + (1|seed) + (1|variant:seed), so runs, not verses, are the replicates.")
    else:
        L.append(f"Not run: {h.get('reason')}")
    br = conf.get("baseline_relative") or {}
    if br:
        L.append("\n### Secondary: H1–H3 relative to the n-gram baseline\n")
        L.append("Outcome = log2 neural bits − log2 n-gram bits per verse. The character 5-gram (`y_ngram_char`) is the "
                 "registered refit; the byte 5-gram (`y_ngram`) is reported but is not script-neutral.\n")
        for col, b in br.items():
            if b.get("H1"):
                L.append(_tost_line(f"{col}: H1 SOV − SVO", b["H1"]))
            if b.get("H2"):
                L.append(_tost_line(f"{col}: H2 agglutinative − fusional", b["H2"]))
            if b.get("H3"):
                L.append(f"- {col}: H3 {_h3_short(b['H3'])}.")
    db = conf.get("dev_best_checkpoint") or {}
    if db:
        L.append("\n### Secondary: test bits at the dev-best checkpoint\n")
        if db.get("H1"):
            L.append(_tost_line("H1 SOV − SVO", db["H1"]))
        if db.get("H2"):
            L.append(_tost_line("H2 agglutinative − fusional", db["H2"]))
        if db.get("H3"):
            L.append(f"- H3 {_h3_short(db['H3'])}.")
    cs = conf.get("coding_sensitivity") or []
    if cs:
        L.append("\n### Coding sensitivity (prereg section 7)\n")
        rows = []
        for c in cs:
            langs = c["langs"] if isinstance(c["langs"], list) else [c["langs"]]
            v = c.get("verdicts") or {}
            flipped = c.get("flipped") or []
            flipped = [flipped] if isinstance(flipped, str) else flipped
            rows.append(dict(change=c["name"], languages=", ".join(langs), H1=v.get("H1", "—"), H2=v.get("H2", "—"),
                             H3=v.get("H3", "—"), coding_sensitive=", ".join(flipped) or ("none" if v else c.get("note", ""))))
        L.append(_table(rows))
    L.append(f"\n_R models took {_f(conf.get('seconds'), 0)} s._\n")
    return L


def _arm_counts(n_langs: int, n_variants: int, n_translations: int = 0) -> str:
    parts = ([f"{n_langs} languages"] * bool(n_langs) + [f"{n_variants} counterfactual variants"] * bool(n_variants)
             + [f"{n_translations} extra translations"] * bool(n_translations))
    return ", ".join(parts) or "no runs"


def verse_section(vd: dict) -> list[str]:
    """Exploratory per-verse difficulty (scdg.analysis.verses); not registered."""
    if not vd:
        return []
    L = ["\n## Which verses are hard everywhere? — exploratory, not registered\n"]
    if vd.get("status") != "ok":
        return L + [f"Skipped: {vd.get('reason')}.\n"]
    c = vd["correlation"]
    L.append(f"{vd['arm']}, tokenizer {vd['tokenizer']}, {c['n_langs']} languages x {c['n_verses']} shared test verses. "
             "Per-content difficulty S = log2 bits centred within language, minus the within-language fit on content "
             f"length ({vd['length_measure']}). Proper-noun density: {vd['proper_noun_density']}. Definitions and "
             "thresholds: `src/scdg/analysis/verses.py`; content types: `data/bible/verse_sections.csv` (provisional).\n")
    tokline = "; ".join(f"{k.replace('verse_mean_rho_', 'verse means, ').replace('_vs_', ' vs ')} rho {_f(v)}"
                        for k, v in c.items() if k.startswith("verse_mean_rho_"))
    L.append(f"- Cross-language agreement of S: mean pairwise Spearman rho {_f(c['mean_pairwise_rho_S'])} (median "
             f"{_f(c['median_pairwise_rho_S'])}, min {_f(c['min_pairwise_rho_S'])}); within family "
             f"{_f(c['within_family_rho_S'])}, between families {_f(c['between_family_rho_S'])}. Total difficulty D "
             f"(length included): {_f(c['mean_pairwise_rho_D'])}.")
    L.append(f"- Split-half reliability of verse means across languages (Spearman-Brown) {_f(c['split_half_reliability_S'])}; "
             f"seed noise ceiling within a language {_f(c['seed_noise_ceiling_S'])}; share of S variance that is shared "
             f"across languages {_f(c['share_variance_shared_S'])}." + (f" {tokline}." if tokline else ""))
    L.append(f"- **{vd['n_hard_everywhere']} verses hard everywhere** (top quintile of S in >= 75% of languages); "
             f"**{vd['n_hard_in_some']} hard in some** (top quintile in >= 20% and bottom half in >= 25%); "
             f"{vd['n_language_specific_pairs']} verse-language pairs more than 3 robust SDs harder than the verse's "
             "cross-language mean.\n")
    if vd.get("hard_everywhere"):
        L.append("Hardest verses everywhere:\n")
        L.append(_table(vd["hard_everywhere"]))
    if vd.get("hard_in_some"):
        L.append("\nMost language-specific hard verses:\n")
        L.append(_table(vd["hard_in_some"]))
    if vd.get("language_specific_by_lang"):
        L.append("\nLanguages with the most language-specific hard verses:\n")
        L.append(_table(vd["language_specific_by_lang"]))
    if vd.get("by_type"):
        L.append("\nBy content type:\n")
        L.append(_table(vd["by_type"]))
    reg = pd.DataFrame(vd.get("regression") or [])
    if not reg.empty:
        L.append("\nVerse-level OLS (HC3 SEs; continuous predictors per 1 SD; content type vs `argument`). Outcomes: "
                 "mean_S per-content difficulty, sd_S_across_langs language-specificity:\n")
        L.append(_table(reg[["outcome", "term", "coef", "ci_lo", "ci_hi", "p", "n", "r2"]]))
    return L


def write(out: Path, summary: dict, ranks: pd.DataFrame, eff: pd.DataFrame, arm: str, tok: str) -> Path:
    L = ["# Analysis report\n"]
    if summary.get("fake"):
        L.append("> **Simulated results.** These numbers come from `scdg.analysis.fake`, not from trained models.\n")
    L.append(f"Results `{summary['results']}` · language table `{summary['languages']}` · {summary['n_runs']} runs · "
             f"arms: " + ", ".join(f"{a} ({_arm_counts(n, (summary.get('n_variants') or {}).get(a, 0), (summary.get('n_translations') or {}).get(a, 0))})"
                                   for a, n in summary["n_langs"].items()) + "\n")
    L.append("Primary outcome: log2 of the total bits needed to encode each held-out verse at the final checkpoint "
             "(prereg section 4). A ranking orders languages by mean log2 bits per verse. Learning speed is the area "
             "under the mean-surprisal curve over the 20 checkpoints divided by the final surprisal.\n")
    if summary.get("failed_runs"):
        L.append(f"**Failed runs** (final surprisal above the first checkpoint; rerun with the next seed): "
                 f"{summary['failed_runs']}\n")
        if summary.get("replacement_runs"):
            L.append(f"Replacement runs used in their place: {summary['replacement_runs']}\n")
        if summary.get("failed_runs_kept"):
            L.append(f"Failed runs kept because no successful replacement exists (language reported as failed): "
                     f"{summary['failed_runs_kept']}\n")

    L.append("## Decision gate (prereg section 6)\n")
    rows = [dict(check=c["gate"], question=c.get("question"), value=c.get("value"), threshold=c.get("threshold"),
                 passed=c.get("passed"), status=c.get("status")) for c in summary["gates"]["checks"]]
    L.append(_table(rows))
    for c in summary["gates"]["checks"]:
        if c["gate"] == "G1a" and c.get("components"):
            L.append("\nG1a seed pairs: " + "; ".join(f"{k} {_f(v)}" for k, v in c["components"].items()))
        if c["gate"] == "G2":
            for lab, k in (("primary", "primary"), ("OpenSubtitles (reported, not the gate)", "secondary_opensubtitles")):
                p = c.get(k)
                if p and p.get("provisional"):
                    L.append(f"\nG2 {lab}, {p['pair']}: rho {_f(p['rho'])} over {p['n_langs']} languages, **provisional**: "
                             f"{p['note']}; one adjacent swap gives {_f(p['one_adjacent_swap'], 2)}.")
                elif p:
                    L.append(f"\nG2 {lab}, {p['pair']}: rho {_f(p['rho'])} over {p['n_langs']} languages; seed bootstrap "
                             f"median {_f(p['boot_median'])}, 95% interval {_f(p['boot_ci'])}, share of draws passing "
                             f"{_f(p['boot_p_pass'])}; one adjacent swap gives {_f(p['one_adjacent_swap'], 2)}.")
        if c["gate"] == "G3":
            if c.get("value") is not None:
                L.append(f"\nG3: between-translation variance {_f(c['var_between_translation'], 5)}, between-language "
                         f"variance {_f(c['var_between_language'], 5)}, {c['n_langs_with_extra']} languages with extra "
                         f"translations: " + "; ".join(
                             f"{u['lang']} (main edition {u['main_edition_year'] or 'year unknown'}; extra "
                             f"{', '.join(u['extra_translations'])})" for u in c.get("languages_used", [])) + ".")
            if c.get("brief_style_eta2") is not None:
                L.append(f"\nG3 (brief's version, reported): translation-style eta squared {_f(c['brief_style_eta2'])}.")
    d = summary["gates"]["decision"]
    L.append(f"\n**Outcome:** `{d['outcome']}`. {d['action']}\n")
    rz = summary["gates"].get("residualized") or {}
    if rz.get("G1a") or rz.get("G2"):
        g1r, g2r = rz.get("G1a") or {}, rz.get("G2") or {}
        L.append("Writing-residualized gate values (reported, not gating; rankings replaced by residuals of the "
                 f"writing-system model): G1a {_f(g1r.get('value'))} ({g1r.get('residualized_on', '')}); "
                 f"G2 {_f(g2r.get('value'))} ({g2r.get('residualized_on', g2r.get('status', ''))}).\n")
    ba = summary["gates"].get("baseline_agreement") or {}
    if ba:
        L.append("Neural vs n-gram compression baseline rankings (Spearman rho): "
                 + "; ".join(f"{k} {_f(v['rho'])} ({v['n_langs']} languages)" for k, v in ba.items()) + ".\n")

    aa = summary["gates"].get("architecture_agreement") or {}
    if aa:
        L.append("Llama-style robustness (exploratory): Spearman rho of the Llama-style ranking against the GPT-2 ranking: "
                 + "; ".join(f"{k} {_f(v['rho'])} ({v['n_langs']} languages)" for k, v in aa.items()) + ".\n")
    cap = summary.get("capacity") or []
    if cap:
        L.append("Capacity arm (prereg section 5, secondary): the H1b contrast (variant − identity, UN English, mean "
                 "log2 bits per sentence) with the larger model, beside the 10M model at the same data size. Never "
                 "pooled into H1b; with one seed there is no interval.\n")
        L.append(_table([dict(arm=r["arm"], model=r["params_label"], variant=r["variant"], seeds=r["n_seeds"],
                              d=r["d"], ci=f"[{_f(r['lo'])}, {_f(r['hi'])}]", seeds_10M=r["n_seeds_10m"],
                              d_10M=r["d_10m"], ci_10M=f"[{_f(r['lo_10m'])}, {_f(r['hi_10m'])}]",
                              d_minus_10M=r["d_minus_10m"]) for r in cap]))
    sc = summary["gates"].get("script_controls") or []
    if sc:
        L.append("Same-text script controls (outside the sample; bits per verse, seed means, final checkpoint):\n")
        L.append(_table(sc))

    L += hypotheses_section(summary.get("confirmatory") or {})

    spec = summary.get("model_spec") or {}
    L.append("\n## Coding notes\n")
    if spec.get("excluded_from_confirmatory"):
        L.append(f"- Left out of the confirmatory H1–H3 models (prereg section 2): {', '.join(spec['excluded_from_confirmatory'])}.")
    if summary.get("byte_premium_source"):
        L.append(f"- Byte premium source: {summary['byte_premium_source']}.")
    if summary.get("morphology_source"):
        L.append(f"- Morphological type source: {summary['morphology_source']}.")
    if spec.get("quality_risk_langs"):
        L.append(f"- High-risk editions (robustness check 4): {', '.join(spec['quality_risk_langs'])}.")
    for col, langs in (summary.get("not_coded") or {}).items():
        L.append(f"- `{col}` not coded for {len(langs)} languages ({', '.join(langs)}); they get the level `not coded`.")
    if spec.get("skipped_columns"):
        L.append(f"\nLanguage-table columns not available (or constant), so left out of the blocks and controls: "
                 f"{', '.join(spec['skipped_columns'])}.\n")

    L.append(f"\n## Rankings ({arm}, mean log2 bits per verse; seed-bootstrap 95% rank interval) — exploratory\n")
    rk = ranks[(ranks["arm"] == arm)]
    if not rk.empty:
        wide, lo, hi = (rk.pivot(index="lang", columns="tokenizer", values=v) for v in ("rank", "rank_lo", "rank_hi"))
        key = tok if tok in wide else wide.columns[0]
        tab = pd.DataFrame({"lang": wide.index})
        for t in wide.columns:
            tab[f"rank ({t})"] = [f"{wide.loc[l, t]:.0f} [{lo.loc[l, t]:.0f}–{hi.loc[l, t]:.0f}]" for l in wide.index]
        tab["_k"] = wide[key].to_numpy()
        L.append(_table(tab.sort_values("_k").drop(columns="_k")))

    if not eff.empty:
        L.append("\n## Counterfactual effects, descriptive (run-level Welch intervals; the registered test is H4 above)\n")
        cols = ["tokenizer", "base", "variant", "cls", "control", "n_seeds", "d_mean_log2_bits", "p_mean_log2_bits",
                "d_auc_norm", "p_auc_norm"]
        L.append(_table(eff[cols]))

    L += verse_section(summary.get("verse_difficulty") or {})

    L.append("\n## Figures (exploratory displays)\n")
    for f in summary["figures"]:
        if f.endswith(".png"):
            L.append(f"![{f}]({f})\n")
    L.append(f"\n_Built in {summary['seconds']} s._\n")
    p = out / "report.md"
    p.write_text("\n".join(L) + "\n")
    return p


def _h3_bounds(p: dict) -> str:
    lo = p.get("lower95_one_sided") or {}
    return ", ".join(f"{k} {_f(v)}" for k, v in lo.items()) or "n/a"


def _h3_rows(p: dict) -> list[dict]:
    D = p.get("D") or {}
    return [dict(block=k, D_g=v, lower95_one_sided=(p.get("lower95_one_sided") or {}).get(k),
                 p_holm=(p.get("p_holm") or {}).get(k), upper_holm=(p.get("upper_holm") or {}).get(k)) for k, v in D.items()]


def _h3_short(s: dict) -> str:
    D = s.get("D") or {}
    return ("D_g " + ", ".join(f"{k} {_f(v)}" for k, v in D.items()) + f"; one-sided 95% lower bounds {_h3_bounds(s)} → "
            f"{s.get('verdict')}")


def _h1b_section(h: dict) -> list[str]:
    L = [f"\n### H1b: {h.get('claim', 'word order across UN data sizes')}\n"]
    if "per_size" not in h:
        L.append(f"Not run: {h.get('reason')}")
        for v, sv in (h.get("secondary") or {}).items():
            L += _h1b_variant_lines(f"Secondary, {v}", sv)
        return L
    L += _h1b_variant_lines(f"Primary, {h.get('primary_variant', 'xov')}", h)
    rsd = h.get("realized_run_sd")
    L.append(f"- Realized run-level SD of log2 b: {_f(rsd, 4)} (registered power: support needs below about 0.03 with "
             "3 seeds, 0.02 at the single-seed 500 MB tier).")
    if h.get("refutation_pattern"):
        L.append(f"- Refutation pattern (registered slope): {h['refutation_pattern']}.")
    for v, sv in (h.get("secondary") or {}).items():
        L += _h1b_variant_lines(f"Secondary, {v}", sv)
    pc = h.get("positive_control") or {}
    if pc.get("ran"):
        L.append(f"- Positive control (graded local shuffle): {pc.get('rule')}.")
        rows = []
        for ps in pc.get("per_size") or []:
            for r in ps.get("doses") or []:
                rows.append(dict(size_mb=ps["size_mb"], dose=r.get("variant"), p=r.get("p_dose"), est=r.get("est"),
                                 ci95=r.get("ci95"), n_seeds=r.get("n_seeds"), in_window=r.get("in_window"),
                                 excludes_0=r.get("excludes_0")))
        L.append(_table(rows, nd=4))
        L.append("- Sensitivity shown: " + "; ".join(f"{ps['size_mb']} MB {_f(ps.get('shown'))} ({ps.get('basis')})"
                                                    for ps in pc.get("per_size") or []) + ".")
        cs = pc.get("slope_per_doubling") or {}
        if "est" in cs:
            L.append(f"- Control slope per doubling ({cs.get('variant')}): {_f(cs['est'], 4)}, 95% CI {_f(cs.get('ci95'), 4)}"
                     + ("; the control's cost shrinks with size, so a verb-final slope is not read as growth."
                        if h.get("control_cost_shrinks") else "."))
    else:
        L.append("- Positive control (local shuffle doses): not run yet; H1b cannot be called informative until it is.")
    pn = h.get("parse_noise") or {}
    for r in pn.get("per_size") or []:
        L.append(_tost_line(f"Parse-noise control ({pn.get('variant')}) − identity, {r['size_mb']} MB", r))
    chf = h.get("consistent_head_final") or []
    for r in (chf if isinstance(chf, list) else []):
        if r:
            L.append(_tost_line(f"Secondary, consistent head-final − identity, {r['size_mb']} MB", r))
    L.append(f"- Verdict: **{h['verdict']}**" + (" (provisional until every size has 3 seeds)." if h.get("provisional") else "."))
    return L


def _h1b_variant_lines(label: str, h: dict) -> list[str]:
    if not h or "per_size" not in h:
        return [f"- {label}: {(h or {}).get('verdict', 'not run')}."]
    L = []
    for r in h["per_size"]:
        L.append(_tost_line(f"{label}, {r['size_mb']} MB (− identity)"
                            + (" — provisional, one seed, joint model" if r.get("provisional") else ""), r)
                 + f" Holm across sizes: p {_f(r.get('p_holm'))}, CI {_f(r.get('ci_holm'))}.")
    s = h.get("slope_per_doubling") or {}
    if "est" in s:
        L.append(f"- {label}: change in the cost per doubling of data {_f(s['est'], 4)} log2 bits, 95% CI {_f(s.get('ci95'), 4)} "
                 "(descriptive).")
    L.append(f"- {label}: verdict {h.get('verdict')}.")
    return L
