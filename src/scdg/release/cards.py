"""Model and dataset cards, rendered from templates in ``release/cards/``.

Templates use ``string.Template`` (``$name``) so rendering needs no extra dependency.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[3]
CARD_DIR = ROOT / "release" / "cards"
GITHUB_URL = "https://github.com/pikulsomesh/same-content-different-grammar"


def _template(name: str) -> Template:
    return Template((CARD_DIR / name).read_text(encoding="utf-8"))


def _lang_names() -> dict[str, str]:
    path = ROOT / "typology" / "config" / "languages.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["lang"]: r["name"] for r in csv.DictReader(f)}


def _final(meta_runs) -> list[str]:
    rows = []
    for r in meta_runs:
        m = r.meta
        rows.append(
            f"| `{r.tag}` | {r.tokenizer} | {r.seed} | {m.get('params', '')} | {m.get('vocab_size', '')} | "
            f"{m.get('train_tokens', '')} |"
        )
    return rows


def model_card(arm: str, lang: str, runs: list, lic: dict) -> str:
    name = _lang_names().get(lang, lang)
    iso = runs[0].meta.get("iso639_3") or lang
    return _template("model_card.md").substitute(
        license=lic["weights_license"] or "other",
        language_iso=iso,
        lang=lang,
        language_name=name,
        arm=arm,
        repo_name=runs[0].model_repo,
        source=lic["source"],
        attribution=lic["attribution"] or "See the training-data source above.",
        runs_table="\n".join(_final(runs)),
        github_url=GITHUB_URL,
    )


def results_card(plan_runs: list[dict]) -> str:
    arms = Counter(r["arm"] for r in plan_runs)
    tiers = Counter(r["release"] for r in plan_runs)
    langs = sorted({r["lang"] for r in plan_runs})
    return _template("dataset_card_results.md").substitute(
        n_runs=len(plan_runs),
        n_langs=len(langs),
        arms_table="\n".join(f"| {a} | {n} |" for a, n in sorted(arms.items())),
        tiers_table="\n".join(f"| {t} | {n} |" for t, n in sorted(tiers.items())),
        github_url=GITHUB_URL,
    )
