"""Per-verse flags for the English Bible counterfactual variants on the held-out test books.

For every test verse and every English variant: whether the transform changed it (rendered text differs
from the parse-and-relinearize identity control, the same test ``build.build_variant`` uses for
``lines_changed_vs_identity``), its UTF-8 bytes and words, and its total dependency length before and
after the transform. Optionally (``--alt-package``) the test split is parsed a second time with another
Stanza English model, and each variant is rendered from that parse too: ``alt_same`` says whether the
two parses give the same output, a per-verse proxy for parser sensitivity (there is no gold parse of the
Bible).

Needs the built Bible corpus (``python data/bible/prepare_bible.py all``) and Stanza 1.15.1 (the pinned
parser, ``pip install -e ".[counterfactual]"``; models download from Hugging Face). The renderer and the
transforms are the ones the counterfactual build uses, so ``bytes`` must equal the ``bytes`` column of
``verse_bits.tsv`` for every trained variant; ``scripts/cf_per_verse_cost.py`` checks that.

    python scripts/cf_verse_flags.py --out results/counterfactual/bible_eng_test_verse_flags.tsv \\
        [--parsed data/processed/conllu/bible/eng] [--alt-package gum]

Dependency length (Futrell, Mahowald and Gibson 2015): sum over words of |position - head position|,
root and punctuation arcs left out, summed over the sentences of a verse. Exploratory only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scdg.counterfactual.build import load_parsed, render_variant  # noqa: E402
from scdg.counterfactual.registry import TRANSFORMS, Variant, variants_for  # noqa: E402
from scdg.counterfactual.sentence import Sentence, format_conllu  # noqa: E402

SRC = ROOT / "data" / "processed" / "bible" / "eng"
SKIP = {"parsenoise"}  # random control, not a grammar transform


def dep_length(s: Sentence) -> int:
    pos = {w.id: i for i, w in enumerate(s.words)}
    return sum(abs(pos[w.id] - pos[w.head]) for w in s.words
               if w.head != 0 and w.upos != "PUNCT" and w.base_rel != "punct" and w.head in pos)


def transformed(sents: list[Sentence], variant: Variant) -> list[Sentence]:
    out = []
    for s in sents:
        for name in variant.tree:
            s = TRANSFORMS[name](s)
        out.append(s)
    return out


def parse_test(lines: list[str], package: str | None, out_dir: Path | None) -> dict[int, list[Sentence]]:
    from scdg.counterfactual.parse import PROCESSORS, legacy_stanza_checkpoints, parse_lines

    import stanza

    procs = PROCESSORS["en"]
    kw = {"package": package} if package else {}
    stanza.download("en", processors=procs, verbose=False, **kw)
    with legacy_stanza_checkpoints():
        nlp = stanza.Pipeline("en", processors=procs, verbose=False, download_method=None, **kw)
    by_line: dict[int, list[Sentence]] = {}
    sents = list(parse_lines(nlp, lines))
    for s in sents:
        by_line.setdefault(int(s.meta["line"]), []).append(s)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "test.conllu").write_text("".join(format_conllu(s) + "\n" for s in sents), encoding="utf-8")
    return by_line


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, default=SRC)
    ap.add_argument("--parsed", type=Path, help="existing CoNLL-U parse dir of --src (test split); parsed here if absent")
    ap.add_argument("--save-parse", type=Path, help="write the default parse here")
    ap.add_argument("--alt-package", help="second Stanza English package for the parser-sensitivity flag (e.g. gum)")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    lines = (args.src / "test.txt").read_text(encoding="utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    ids = (args.src / "test_ids.txt").read_text(encoding="utf-8").split("\n")[: len(lines)]
    main_parse = load_parsed(args.parsed, "test") if args.parsed else parse_test(lines, None, args.save_parse)
    alt = parse_test(lines, args.alt_package, None) if args.alt_package else None

    variants = [v for v in variants_for("eng") if not set(v.tree) & SKIP]
    identity = next(v for v in variants if v.name == "identity")
    rows, summary = [], {}
    for v in variants:
        n_changed = 0
        for i, vid in enumerate(ids):
            sents = main_parse.get(i)
            if not sents:
                raise SystemExit(f"line {i} ({vid}) has no parse")
            text = render_variant(sents, v, TRANSFORMS)
            base = render_variant(sents, identity, TRANSFORMS)
            changed = text != base
            n_changed += changed
            row = {"verse_id": vid, "variant": v.name, "changed": int(changed),
                   "bytes": len(text.encode("utf-8")), "words": len(text.split()),
                   "dl_identity": sum(dep_length(s) for s in sents),
                   "dl_variant": sum(dep_length(s) for s in transformed(sents, v)),
                   "n_sentences": len(sents)}
            if alt is not None:
                a = alt.get(i) or []
                row["alt_same"] = int(" ".join(render_variant(a, v, TRANSFORMS).split()) == " ".join(text.split()))
                row["alt_changed"] = int(render_variant(a, v, TRANSFORMS) != render_variant(a, identity, TRANSFORMS))
            rows.append(row)
        summary[v.name] = {"verses": len(ids), "changed": n_changed}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    import stanza
    import torch

    meta = {"stanza": stanza.__version__, "torch": torch.__version__, "alt_package": args.alt_package,
            "src": str(args.src.relative_to(ROOT)) if args.src.is_relative_to(ROOT) else str(args.src),
            "variants": summary}
    args.out.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
