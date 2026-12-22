"""Model and dataset cards, rendered from templates in ``release/cards/``.

Templates use ``string.Template`` (``$name``) so rendering needs no extra dependency.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[3]
CARD_DIR = ROOT / "release" / "cards"
GITHUB_URL = "https://github.com/pikulsomesh/same-content-different-grammar"


def _template(name: str) -> Template:
    return Template((CARD_DIR / name).read_text(encoding="utf-8"))


DATASHEET_URL = GITHUB_URL + "/blob/main/release/datasheets/{}.md"


def _read_csv(rel: str) -> list[dict]:
    path = ROOT / rel
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _lang_info() -> dict[str, dict]:
    """Display name and ISO 639-3 code of the text, per project language code."""
    info: dict[str, dict] = {}
    for r in _read_csv("typology/config/languages.csv"):
        info[r["lang"]] = {"name": r["name"], "iso": r.get("text_iso639_3") or r.get("iso639_3") or r["lang"]}
    for rel in ("data/bible/selection.csv", "data/bible/extras.csv", "data/bible/extra_translations.csv"):
        for r in _read_csv(rel):
            cur = info.setdefault(r["lang"], {})
            cur.setdefault("name", r.get("language") or r["lang"])
            cur.setdefault("iso", r.get("text_iso639_3") or r["lang"])
            if "__" in r["lang"]:
                cur["name"] = f"{r.get('language') or r['lang']}, {r.get('title', '').strip()}"
    for r in _read_csv("data/nway/opensubs_langs.csv"):
        info.setdefault(r["lang"], {"name": r["name"], "iso": r["lang"]})
    return info


# Arm family -> (datasheet, one-line description, unit of evaluation, domain note). Longest prefix wins.
ARMS = {
    "bible": ("bible", "50-language New Testament arm, one translation per language", "verse",
              "The training text is one translation of the New Testament. It carries that domain's vocabulary, "
              "register and translation style, and the translation style differs between languages."),
    "bible-xt": ("bible-second-translations", "second translations of 8 sample languages for gate G3", "verse",
                 "The training text is a second New Testament translation of a sample language, used to measure "
                 "how much the choice of translation moves a language's result."),
    "bible-cf": ("counterfactual-variants", "counterfactual grammar variants of the Bible text", "verse",
                 "The training text is a deliberately ungrammatical, rule-based rewrite of a Bible translation. "
                 "It is not a natural language and must not be presented as one."),
    "bible-ngram": ("bible", "registered n-gram baseline on the Bible arm", "verse",
                    "This is an n-gram baseline, not a neural model."),
    "bible-llama": ("bible", "Llama-style architecture robustness check on the Bible arm", "verse",
                    "The training text is one translation of the New Testament (see the Bible datasheet)."),
    "rq4": ("counterfactual-variants", "exploratory engineered-variant arm, RQ4", "verse",
            "The training text is an engineered rewrite of English, not a natural language."),
    "un": ("un-slices", "UN Parallel Corpus scale arm", "sentence",
           "The training text is United Nations parliamentary and administrative documents, mostly translated "
           "from English: formal register, narrow topics."),
    "os": ("opensubtitles", "OpenSubtitles scale arm, metrics only", "subtitle line",
           "The training text is film and TV subtitles: short conversational lines, often translated."),
    "smoke": ("bible", "smoke test on toy data", "verse", "Toy data written by test code; not a research model."),
}


def arm_family(arm: str) -> tuple[str, str, str, str]:
    best = max((k for k in ARMS if arm == k or arm.startswith(k + "-")), key=len, default=None)
    if best is None:
        return ("bible", arm, "verse", "See the datasheet for the training text's domain.")
    return ARMS[best]


def _final_bits(run) -> str:
    curve = Path(run.path) / "curve.jsonl"
    if not curve.exists():
        return ""
    last = None
    for line in curve.read_text().splitlines():
        if line.strip():
            last = line
    if last is None:
        return ""
    v = json.loads(last).get("test_bits_per_verse")
    return f"{v:.1f}" if isinstance(v, (int, float)) else ""


def _fmt_int(v) -> str:
    return f"{v:,}" if isinstance(v, int) else str(v or "")


def _final(meta_runs) -> list[str]:
    rows = []
    for r in meta_runs:
        m = r.meta
        rows.append(
            f"| `{r.tag}` | {r.tokenizer} | {r.seed} | {_fmt_int(m.get('params'))} | {_fmt_int(m.get('vocab_size'))} | "
            f"{_fmt_int(m.get('train_tokens'))} | {_final_bits(r)} |"
        )
    return rows


RECIPE_FIELDS = [
    ("model", "arch", "Architecture"), ("model", "n_layer", "Layers"), ("model", "n_head", "Heads"),
    ("model", "n_embd", "Width"), ("model", "block_size", "Context (tokens)"), ("model", "dropout", "Dropout"),
    ("train", "epochs", "Epochs"), ("train", "batch_size", "Batch (documents)"), ("train", "lr", "Peak learning rate"),
    ("train", "min_lr_ratio", "Min learning-rate ratio"), ("train", "warmup_frac", "Warmup fraction"),
    ("train", "weight_decay", "Weight decay"), ("train", "grad_clip", "Gradient clip"),
]


def _size(runs) -> str:
    """Parameter range of the released checkpoints, e.g. ``1.4 to 1.6 million``."""
    n = sorted({f"{r.meta['params'] / 1e6:.1f}" for r in runs if isinstance(r.meta.get("params"), int)}, key=float)
    if not n:
        return "a few million"
    return f"{n[0]} million" if len(n) == 1 else f"{n[0]} to {n[-1]} million"


def _recipe(meta: dict, byte: bool = False) -> str:
    cfg = meta.get("config") or {}
    rows = ["| Setting | Value |", "| --- | --- |"]
    for sec, key, label in RECIPE_FIELDS:
        v = (cfg.get(sec) or {}).get(key)
        if v is not None:
            rows.append(f"| {label} | {v} |")
        if key == "block_size" and byte and (cfg.get("model") or {}).get("byte_block_size"):
            rows.append(f"| Context, byte models (positions) | {cfg['model']['byte_block_size']} |")
    for key, label in (("backend", "Backend"), ("total_steps", "Optimizer steps"), ("train_verses", "Training documents"),
                       ("train_bytes", "Training bytes"), ("test_verses", "Held-out documents"), ("eval_split", "Scored split")):
        if meta.get(key) is not None:
            rows.append(f"| {label} | {_fmt_int(meta[key])} |")
    rows.append("| Optimizer | AdamW, cosine decay with warmup |")
    return "\n".join(rows)


def _variant_note(arm: str, lang: str, src_lang: str) -> str:
    if "-cf-" in lang:
        variant = lang.split("-cf-", 1)[1]
        return (f"- **Variant:** `{variant}`, a deterministic rewrite of the `{src_lang}` text "
                f"(control: `{src_lang}-cf-identity`); see `counterfactual/README.md` for what it changes "
                "and what the label does not claim.\n")
    if src_lang != lang and "__" not in lang:
        return f"- **Variant:** same text as `{src_lang}`, rewritten in another script (script-only control).\n"
    return ""


def model_card(arm: str, lang: str, runs: list, lic: dict) -> str:
    from .licenses import source_lang

    info = _lang_info()
    src = source_lang(lang)
    name = info.get(lang, {}).get("name") or info.get(src, {}).get("name", lang)
    if src != lang and "__" not in lang:
        name = f"{info.get(src, {}).get('name', src)} ({lang})"
    iso = runs[0].meta.get("iso639_3") or info.get(lang, {}).get("iso") or info.get(src, {}).get("iso") or src
    sheet, desc, unit, domain = arm_family(arm)
    m0 = runs[0].meta
    return _template("model_card.md").substitute(
        license=lic["weights_license"] or "other",
        language_iso=iso,
        lang=lang,
        language_name=name,
        arm=arm,
        arm_description=desc,
        repo_name=runs[0].model_repo,
        source=lic["source"],
        attribution=lic["attribution"] or "See the training-data source above.",
        datasheet_url=DATASHEET_URL.format(sheet),
        variant_note=_variant_note(arm, lang, src),
        unit=unit,
        domain_note=domain,
        runs_table="\n".join(_final(runs)),
        recipe_table=_recipe(m0, byte=any(r.tokenizer == "byte" for r in runs)),
        model_size=_size(runs),
        first_tag=runs[0].tag,
        code_version=m0.get("code_version", "unknown"),
        git_sha=(m0.get("git_sha") or "unknown")[:12],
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
