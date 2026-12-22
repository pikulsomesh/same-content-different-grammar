"""One-command analysis build: results tree + language table -> tables, gates, registered models, figures, report."""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import counterfactual, export, figures, gates, metrics, normalization, report, rstats, verses
from . import languages as languages_mod
from .load import load_languages, load_results

EXTRAS_CSV = "data/bible/extras.csv"  # same-text script controls, outside the 50-language sample


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def is_fake(results: Path) -> bool:
    return (Path(results).parent / "truth.json").exists()


def run(
    results: str | Path,
    languages: str | Path,
    out: str | Path,
    arm: str = "bible",
    tokenizer: str = "bpe",
    n_boot: int = 2000,
    make_figures: bool = True,
    confirmatory: bool = True,
    repo: str | Path = ".",
    byte_premium: str = "published",
    verse_meta: str | Path | None = None,
) -> dict:
    t0 = time.time()
    out = Path(out)
    tables, figdir, model_dir = out / "tables", out / "figures", out / "model_data"
    tables.mkdir(parents=True, exist_ok=True)
    fake = is_fake(Path(results))

    loaded = load_results(results)
    # Failed-run rule (prereg section 8): a replacement seed takes a failed run's place; see registered_runs.
    res = loaded.registered()
    if str(languages) == "auto":
        langs = languages_mod.build(repo, byte_premium=byte_premium)
        languages = "built from typology/data/features_coded.csv + data/bible/selection.csv"
    else:
        langs = load_languages(languages)
    langs.to_csv(tables / "languages_used.csv", index=False)
    # The same-text script controls of data/bible/extras.csv (e.g. uig-latn) are not part of the sample: they enter
    # no gate, ranking, figure or model, and are compared with their twin language in their own table. Any other
    # natural-language run of the primary arm must be in the language table: it is never dropped silently.
    nat_primary = (res.runs["arm"] == arm) & res.runs["variant"].isna()
    outside = nat_primary & ~res.runs["lang"].isin(set(langs["lang"]))
    extras_csv = Path(repo) / EXTRAS_CSV
    known_extras = set(pd.read_csv(extras_csv, dtype=str)["lang"].dropna()) if extras_csv.exists() else set()
    unknown = sorted(set(res.runs.loc[outside & ~res.runs["lang"].isin(known_extras), "lang"]))
    if unknown:
        raise ValueError(f"{arm} runs for languages in neither the language table ({languages}) nor "
                         f"{EXTRAS_CSV}: {unknown}. Add them to the table or remove the runs; they are not dropped "
                         "silently.")
    is_extra = outside
    extras = res.runs[is_extra]
    runs = res.runs[~is_extra].reset_index(drop=True)
    extra_keys = set(map(tuple, extras[["arm", "lang"]].to_numpy()))
    curves = metrics.mean_curves(res.curves[[k not in extra_keys for k in zip(res.curves["arm"], res.curves["lang"])]])
    seed_sum = pd.concat([metrics.seed_summary(res.runs, v)
                          for v in ("mean_log2_bits", "final_bits_per_item", "auc_norm")], ignore_index=True)
    # Rankings order languages: counterfactual variants (e.g. the UN English variants in un-*) are not languages.
    ranks = metrics.rankings(runs[runs["variant"].isna()], n_boot=n_boot)
    res.runs.drop(columns=["recipe", "data_sha"], errors="ignore").to_csv(tables / "runs.csv", index=False)
    curves.to_csv(tables / "curves_seed_mean.csv", index=False)
    seed_sum.to_csv(tables / "seed_summary.csv", index=False)
    ranks.to_csv(tables / "rankings.csv", index=False)

    # Every gate needs its registered languages (data/bible/selection.csv, extra_translations.csv) before it can be
    # decided; a fake tree registers the languages it was generated with.
    if fake:
        from .fake import XT_LANGS
        registered = {"G1a": sorted(langs["lang"]), "G3": [l for l in XT_LANGS if l in set(langs["lang"])]}
    else:
        registered = gates.registered_sample(repo)
    gate = gates.run_gates(runs, langs, n_boot=n_boot, extras=extras, registered=registered)
    eff = counterfactual.effects(runs, arm)
    eff.to_csv(tables / "counterfactual_descriptive.csv", index=False)
    cap = counterfactual.capacity_effects(runs)
    if not cap.empty:
        cap.to_csv(tables / "capacity_arm.csv", index=False)

    # Exploratory per-verse difficulty (not registered). Proper-noun density comes from verse_meta.csv: the fake
    # tree writes one beside truth.json; for real results build it after the freeze (python -m scdg.analysis verse-meta).
    generated = export.is_generated_arm(arm)
    if verse_meta is None and not generated:
        # real data: a local rebuild in build/ wins, else the committed copy (built once after the prereg-v1 tag)
        cands = [Path(results).parent / "verse_meta.csv"] if fake else \
            [Path(repo) / "build" / "verse_meta.csv", Path(repo) / "data" / "bible" / "verse_meta.csv"]
        verse_meta = next((c for c in cands if c.exists()), None)
    # Bible content types and proper-noun densities are keyed by verse id; a generated corpus has neither.
    vd = verses.analyze(res, langs, results, tables, arm=arm, tokenizer=tokenizer,
                        sections=None if generated else Path(repo) / verses.SECTIONS_CSV, verse_meta=verse_meta)
    vd_plot = vd.pop("_plot", None)

    spec = export.export(res, langs, model_dir, arm=arm, n_boot=n_boot)
    conf = rstats.run_confirmatory(model_dir, out / "confirmatory.json") if confirmatory else \
        dict(status="skipped", reason="--no-confirmatory")

    # Exploratory (not registered): rankings and H1-H3 primary refits with costs per character, word and byte.
    norm = normalization.run(res, langs, out, spec if confirmatory else None, arm=arm, repo=repo, n_boot=n_boot,
                             units_csv=Path(results).parent / "units.csv" if fake else None)

    figs = []
    if make_figures:
        figures.set_note("SIMULATED RESULTS (fake data for pipeline testing)" if fake else None)
        figs += figures.h1b_scale(runs, figdir)
        figs += figures.learning_curves(curves, langs, figdir, arm, tokenizer)
        figs += figures.ranking_forest(seed_sum[~seed_sum["lang"].isin(set(extras["lang"]))
                                               | (seed_sum["arm"] != arm)], langs, figdir, arm)
        g1b = next(c for c in gate["checks"] if c["gate"] == "G1b")
        figs += figures.tokenizer_agreement(ranks, figdir, arm, rho=g1b.get("value"))
        nat = runs[runs["variant"].isna()]
        figs += figures.scale_slopes(nat, figdir, ("un-5mb", "un-50mb", "un-500mb"), "fig4a_scale_un",
                                     "UN six: do rankings hold as data grows? (G2 gate: 5 MB vs 500 MB)")
        figs += figures.scale_slopes(nat, figdir, ("os-5mb", "os-smax"), "fig4b_scale_opensubtitles",
                                     "OpenSubtitles ten (reported beside G2)")
        if not eff.empty:
            figs += figures.counterfactual_forest(eff, figdir, tokenizer)
        figs += figures.ngram_agreement(seed_sum, langs, figdir, arm, tokenizer)
        if vd_plot is not None:
            figs += figures.verse_difficulty(vd_plot, figdir, arm, tokenizer)

    summary = _jsonable(dict(
        results=str(results), languages=str(languages), fake=fake,
        n_runs=int(len(runs)), arms=res.arms,
        n_langs={a: int(runs.loc[(runs["arm"] == a) & runs["variant"].isna(), "lang"].nunique()) for a in res.arms},
        n_variants={a: int(runs.loc[(runs["arm"] == a) & runs["lang"].str.contains("-cf-", regex=False), "lang"]
                           .nunique()) for a in res.arms},
        n_translations={a: int(runs.loc[(runs["arm"] == a) & runs["lang"].str.contains("__", regex=False), "lang"]
                               .nunique()) for a in res.arms},
        script_controls=sorted(extras["lang"].unique()),
        failed_runs=loaded.runs.loc[loaded.runs["failed"], ["arm", "lang", "tokenizer", "seed"]].to_dict("records"),
        replacement_runs=runs.loc[runs["rerun"], ["arm", "lang", "tokenizer", "seed"]].to_dict("records"),
        failed_runs_kept=runs.loc[runs["failed"], ["arm", "lang", "tokenizer", "seed"]].to_dict("records"),
        gates=gate, confirmatory=conf, model_spec=spec, not_coded=languages_mod.coverage(langs),
        byte_premium_source=str(langs["byte_premium_source"].iloc[0]) if "byte_premium_source" in langs else None,
        morphology_source=str(langs["morphology_source"].iloc[0]) if "morphology_source" in langs else None,
        verse_difficulty=vd,
        figures=[str(p.relative_to(out)) for p in figs],
        seconds=round(time.time() - t0, 1),
    ))
    summary["normalization"] = _jsonable(norm)
    summary["capacity"] = _jsonable(cap.to_dict("records"))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    report.write(out, summary, ranks, eff, arm, tokenizer)
    with (out / "report.md").open("a") as fh:
        fh.write(normalization.report_section(summary["normalization"], tokenizer))
    return summary
