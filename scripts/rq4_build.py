"""Build RQ4 training text (exploratory arm).

Examples
--------
Engineered English variant from a parsed corpus (one sentence per verse, CoNLL-U):
    python scripts/rq4_build.py variant --conllu en.conllu --pipeline regularize_en,case,sov --out variant.txt
Fixed variants and the "creolized French" ladder use the same command:
    python scripts/rq4_build.py variant --conllu fr.conllu --pipeline creole --out fr_creole.txt
Select features from counterfactual results (JSON: {"transform": [per-verse delta, ...], ...}):
    python scripts/rq4_build.py select --effects deltas.json --out selection.json
Spec language from synthetic content specs (JSONL) or from parse-derived frames (Bible fallback):
    python scripts/rq4_build.py specs --jsonl specs.jsonl --fmt compact --out specs.txt
    python scripts/rq4_build.py frames --conllu en.conllu --fmt compact --out frames.txt

The CoNLL-U input must hold one sentence per line of the base corpus, in the same order, so line i of every
output is still the same verse.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scdg.rq4 import compose, morph, spec_language
from scdg.rq4.types import read_conllu, render


def _pipeline(arg: str) -> list[str]:
    if arg == "creole":
        return list(morph.CREOLE_LADDER)
    if arg in compose.FIXED_VARIANTS:
        return compose.FIXED_VARIANTS[arg]
    return [p for p in arg.split(",") if p]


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
        if a.pipeline == "creole":
            transforms = morph.RQ4_TRANSFORMS
            sents = read_conllu(a.conllu)
            lines = []
            for sent in sents:
                for n in names:  # ladder order is fixed, not canonical feature order
                    sent = transforms[n](sent)
                lines.append(render(sent))
        else:
            lines = [render(compose.apply_pipeline(sent, names)) for sent in read_conllu(a.conllu)]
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
