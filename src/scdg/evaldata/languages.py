"""The study's language table, mapped to each evaluation set's own language codes."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
TABLE = REPO_ROOT / "data" / "eval" / "eval_languages.csv"

DATASET_COLUMNS = ("flores_plus", "belebele", "xm3600", "massive", "multiblimp")


@dataclass(frozen=True)
class EvalLanguage:
    language: str
    iso639_3: str
    codes: dict[str, str]  # dataset -> that dataset's code ("" if not covered)
    notes: str = ""

    def code(self, dataset: str) -> str | None:
        return self.codes.get(dataset) or None


def load_table(path: Path | str = TABLE) -> list[EvalLanguage]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        codes = {d: (r.get(d) or "").strip() for d in DATASET_COLUMNS}
        out.append(EvalLanguage(r["language"], r["iso639_3"], codes, r.get("notes", "")))
    isos = [l.iso639_3 for l in out]
    if len(set(isos)) != len(isos):
        raise ValueError(f"duplicate iso639_3 codes in {path}")
    return out


def covered(dataset: str, table: list[EvalLanguage] | None = None) -> dict[str, str]:
    """Map study ISO 639-3 code -> dataset code, for languages the dataset covers."""
    table = table if table is not None else load_table()
    return {l.iso639_3: l.codes[dataset] for l in table if l.codes.get(dataset)}


def select(langs: list[str] | None, table: list[EvalLanguage] | None = None) -> list[EvalLanguage]:
    table = table if table is not None else load_table()
    if not langs:
        return table
    by_iso = {l.iso639_3: l for l in table}
    missing = [x for x in langs if x not in by_iso]
    if missing:
        raise KeyError(f"not in the language table: {missing}")
    return [by_iso[x] for x in langs]


def coverage_markdown(table: list[EvalLanguage] | None = None) -> str:
    """A Markdown coverage matrix (one row per language, one column per dataset)."""
    table = table if table is not None else load_table()
    head = "| Language | ISO 639-3 | " + " | ".join(DATASET_COLUMNS) + " |"
    sep = "| --- | --- | " + " | ".join("---" for _ in DATASET_COLUMNS) + " |"
    lines = [head, sep]
    for l in table:
        cells = [f"`{l.codes[d]}`" if l.codes[d] else "–" for d in DATASET_COLUMNS]
        lines.append(f"| {l.language} | {l.iso639_3} | " + " | ".join(cells) + " |")
    totals = [str(sum(1 for l in table if l.codes[d])) for d in DATASET_COLUMNS]
    lines.append(f"| **Covered** | {len(table)} | " + " | ".join(f"**{t}**" for t in totals) + " |")
    return "\n".join(lines) + "\n"
