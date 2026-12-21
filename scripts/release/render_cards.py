"""Render model cards from run records, for review before any upload. Writes files only; no network.

    python scripts/release/render_cards.py --runs results --out build/cards

One card per arm x language (``<out>/scdg-<arm>-<lang>.md``), filled from each run's ``meta.json`` and
``curve.jsonl``. A card is written only where the training-text license allows releasing weights; runs that
are metrics-only or still pending are listed in ``<out>/index.md`` with the reason, so nothing is hidden.
``scripts/release/hf_push.py`` renders the same cards when it stages an upload.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.release.cards import model_card  # noqa: E402
from scdg.release.export import find_runs  # noqa: E402
from scdg.release.licenses import load_audit, run_license  # noqa: E402


def render(runs_root: str | Path, out: str | Path, audit: dict, arms: list[str] | None = None) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[str, str], list] = {}
    for run in find_runs(runs_root, arms):
        groups.setdefault((run.arm, run.lang), []).append(run)
    rows = []
    for (arm, lang), runs in sorted(groups.items()):
        lic = run_license(arm, lang, audit)
        row = {"repo": runs[0].model_repo, "arm": arm, "lang": lang, "runs": len(runs), "release": lic["release"],
               "license": lic["weights_license"] or "-", "card": ""}
        if lic["release"] == "weights+metrics":
            path = out / f"{runs[0].model_repo}.md"
            path.write_text(model_card(arm, lang, runs, lic), encoding="utf-8")
            row["card"] = path.name
        rows.append(row)
    lines = ["# Model cards (preview)", "", "| Repository | Runs | Release tier | Weights license | Card |",
             "| --- | --- | --- | --- | --- |"]
    for r in rows:
        if r["card"]:
            card = f"[{r['card']}]({r['card']})"
        elif r["release"] == "metrics-only":
            card = "not released (metrics only)"
        else:
            card = "weights wait for a license check"
        lines.append(f"| `{r['repo']}` | {r['runs']} | {r['release']} | {r['license']} | {card} |")
    (out / "index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rows


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", default=str(ROOT / "results"))
    p.add_argument("--out", default=str(ROOT / "build" / "cards"))
    p.add_argument("--audit", default=str(ROOT / "release" / "bible_licenses.csv"))
    p.add_argument("--arms", nargs="*", default=None)
    args = p.parse_args(argv)
    audit = load_audit(args.audit) if Path(args.audit).exists() else {}
    rows = render(args.runs, args.out, audit, args.arms)
    n = sum(1 for r in rows if r["card"])
    print(f"{len(rows)} model repositories, {n} cards written to {args.out} (index.md lists the rest)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
