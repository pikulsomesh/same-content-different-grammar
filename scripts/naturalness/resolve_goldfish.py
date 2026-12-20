"""Fix which Goldfish checkpoint (and FineWeb-2 reference config) each study language uses.

Writes ``configs/goldfish_models.csv`` with one row per language in ``typology/config/languages.csv``:
the model id, its size, the pinned revision (commit sha), the training-data sources named on the model
card, whether those sources look Bible-derived (which would make Bible text look "natural"), and the
FineWeb-2 reference config. Needs network access to huggingface.co (GitHub runners have it).

    python scripts/naturalness/resolve_goldfish.py [--out configs/goldfish_models.csv]
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

from scdg.naturalness.goldfish import MODEL_TABLE, ORG, code_candidates, pick_model, study_languages
from scdg.naturalness.reference import FINEWEB2, fineweb2_config

BIBLE_HINTS = re.compile(r"bible|ebible|jw300|jw\b|biblenlp|christian", re.I)
# Multi-source crawls whose low-resource portions include religious (Bible/JW) text.
MAYBE_BIBLE = re.compile(r"glot500|nllb", re.I)


def bible_flag(sources: str) -> str:
    """``yes`` (a Bible source is named), ``possible`` (Glot500/NLLB), ``no``, or empty if unknown."""
    if not sources:
        return ""
    if BIBLE_HINTS.search(sources):
        return "yes"
    return "possible" if MAYBE_BIBLE.search(sources) else "no"


def card_sources(api, model_id: str) -> str:
    """Dataset names listed on a Goldfish model card (metadata, else the README's data line)."""
    try:
        info = api.model_info(model_id, expand=["cardData"])
        data = (info.card_data or {}).get("datasets") if info.card_data else None
        if data:
            return ";".join(data)
    except Exception:  # noqa: BLE001 - metadata layout varies; fall back to README
        pass
    try:
        from huggingface_hub import hf_hub_download

        text = Path(hf_hub_download(model_id, "README.md")).read_text(encoding="utf-8", errors="replace")
        lines = [ln.strip() for ln in text.splitlines() if re.search(r"(?i)data(set)? sources?|trained on", ln)]
        return " | ".join(lines)[:500]
    except Exception:  # noqa: BLE001
        return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(MODEL_TABLE))
    args = ap.parse_args(argv)

    from huggingface_hub import HfApi

    api = HfApi()
    available = {m.id.split("/", 1)[1] for m in api.list_models(author=ORG)}
    print(f"{len(available)} Goldfish models on the Hub", file=sys.stderr)
    try:
        ref_configs = {
            Path(e.path).name for e in api.list_repo_tree(FINEWEB2, repo_type="dataset", path_in_repo="data")
        }
    except Exception as e:  # noqa: BLE001
        print(f"could not list FineWeb-2 configs: {e}", file=sys.stderr)
        ref_configs = set()

    rows = []
    for lang in study_languages():
        cands = code_candidates(lang)
        model_id = pick_model(cands, available)
        rev = sources = ""
        if model_id:
            rev = api.model_info(model_id).sha or ""
            sources = card_sources(api, model_id)
        ref = fineweb2_config(lang, ref_configs)
        ref_ok = lang["lang"] == "eng" or ref in ref_configs
        rows.append(
            {
                "lang": lang["lang"],
                "name": lang["name"],
                "candidates": " ".join(cands),
                "model_id": model_id or "",
                "size": model_id.rsplit("_", 1)[1] if model_id else "",
                "revision": rev,
                "train_sources": sources,
                "bible_in_training": bible_flag(sources),
                "ref_config": ref if ref_ok else "",
            }
        )
        print(f"{lang['lang']:4} {model_id or '-':40} ref={ref if ref_ok else '-'}", file=sys.stderr)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    missing = [r["lang"] for r in rows if not r["model_id"]]
    print(f"wrote {out}: {len(rows) - len(missing)}/{len(rows)} languages have a Goldfish model; "
          f"missing: {' '.join(missing) or 'none'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
