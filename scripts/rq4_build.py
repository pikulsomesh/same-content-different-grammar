"""Build RQ4 training text (exploratory arm).

Examples
--------
Engineered English variant from a parsed corpus (CoNLL-U from scdg.counterfactual.parse; sentences carry
``# line`` and are joined back into one line per verse, as the counterfactual builder does):
    python scripts/rq4_build.py variant --conllu en.conllu --pipeline regularize_en,case,sov --out variant.txt
Fixed variants and the "creolized French" ladder use the same command:
    python scripts/rq4_build.py variant --conllu fr.conllu --pipeline creole --out fr_creole.txt
Select features from counterfactual results (JSON: {"transform": [per-verse delta, ...], ...}):
    python scripts/rq4_build.py select --effects deltas.json --out selection.json
Spec language from synthetic content specs (JSONL) or from parse-derived frames (Bible fallback):
    python scripts/rq4_build.py specs --jsonl specs.jsonl --fmt compact --out specs.txt
    python scripts/rq4_build.py frames --conllu en.conllu --fmt compact --out frames.txt

For ``variant`` the output has one line per ``# line`` value (0 .. max), so line i is still verse i; a verse with
no parsed sentence becomes an empty line. ``frames`` still writes one line per sentence.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scdg.counterfactual.build import render_variant
from scdg.counterfactual.registry import Variant
from scdg.rq4 import compose, morph, spec_language
from scdg.rq4.types import read_conllu


def _pipeline(arg: str) -> list[str]:
    if arg == "creole":
        return list(morph.CREOLE_LADDER)
    if arg in compose.FIXED_VARIANTS:
        return compose.FIXED_VARIANTS[arg]
    return [p for p in arg.split(",") if p]


def _verses(sents) -> list[list]:
    """Sentences grouped into verses by ``# line`` (as scdg.counterfactual.build.load_parsed); a verse with no
    parse (a blank line of the base corpus) gives an empty list, so line i of the output is still verse i."""
    by_line: dict[int, list] = {}
    for s in sents:
        by_line.setdefault(int(s.meta["line"]), []).append((int(s.meta.get("sent", 0)), s))
    n = max(by_line, default=-1) + 1
    return [[s for _, s in sorted(by_line.get(i, []), key=lambda x: x[0])] for i in range(n)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("variant")
    v.add_argument("--conllu", required=True)
    v.add_argument("--pipeline", required=True, help="comma list, 'creole', or a FIXED_VARIANTS name")
    v.add_argument("--out", required=True)
    s = sub.add_parser("select")
    s.add_argument("--effects", required=True)
    s.add_argument("--out", required=True)
    sp = sub.add_parser("specs")
    sp.add_argument("--jsonl", required=True)
    sp.add_argument("--fmt", default="compact", choices=["compact", "json"])
    sp.add_argument("--out", required=True)
    fr = sub.add_parser("frames")
    fr.add_argument("--conllu", required=True)
    fr.add_argument("--fmt", default="compact", choices=["compact", "json"])
    fr.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    lines: list[str]
    if a.cmd == "variant":
        names = _pipeline(a.pipeline)
        # ladder order is fixed, not canonical feature order; everything else stacks in canonical order
        tree_fns = dict(morph.RQ4_TRANSFORMS) if a.pipeline == "creole" else compose.registry()
        tree = names if a.pipeline == "creole" else compose.build_pipeline(names)
        missing = [n for n in tree if n not in tree_fns]
        if missing:
            raise KeyError(f"transforms not available yet: {missing}")
        variant = Variant(a.pipeline, "rq4", "rq4", tree=tuple(tree))
        lines = [render_variant(sents, variant, tree_fns) for sents in _verses(read_conllu(a.conllu))]
    elif a.cmd == "select":
        effects = json.loads(Path(a.effects).read_text())
        sel = compose.select_features(compose.FeatureEffect(k, v) for k, v in effects.items())
        Path(a.out).write_text(json.dumps({"chosen": sel.chosen, "table": sel.table}, indent=2))
        print(" + ".join(sel.chosen) or "(no helpful feature: engineered variant = identity control)")
        return 0
    elif a.cmd == "specs":
        with open(a.jsonl, encoding="utf-8") as fh:
            lines = [spec_language.serialize_spec(json.loads(l), a.fmt) for l in fh if l.strip()]
    else:
        lines = [spec_language.serialize_frames(spec_language.frames_from_sentence(s), a.fmt)
                 for s in read_conllu(a.conllu)]
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(lines)} lines to {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
