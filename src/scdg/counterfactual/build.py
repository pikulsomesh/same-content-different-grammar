"""Build counterfactual corpus variants from parsed Bible text.

Reads the CoNLL-U written by :mod:`scdg.counterfactual.parse` and writes one directory per variant
in the Bible data contract::

    data/processed/bible/<lang>-cf-<variant>/train.txt   # one verse per line, same order as the source
    data/processed/bible/<lang>-cf-<variant>/dev.txt    # dev books: RQ4 selection, dev-best checkpoint
    data/processed/bible/<lang>-cf-<variant>/test.txt
    data/processed/bible/<lang>-cf-<variant>/<split>_ids.txt  # every one copied from the source
    data/processed/bible/<lang>-cf-<variant>/cf_stats.json # what changed, for the paper

    python -m scdg.counterfactual.build --lang eng \\
        --src data/processed/bible/eng --parsed data/processed/conllu/bible/eng \\
        --out-root data/processed/bible [--variants sov,case]

Compare each variant with ``<lang>-cf-identity`` (parsed and re-rendered with no change), not with
the raw source, so that tokenization and spacing artifacts cancel out.
"""

from __future__ import annotations

import argparse
import json
import shutil
import warnings
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from .morph import GenderRemover, audit_gender_remove
from .registry import TEXT_INVERSES, TEXT_TRANSFORMS, TRANSFORMS, Variant, variants_for
from .sentence import Sentence, read_conllu, render

SPLITS = ("train", "dev", "test")
# fusion.corpus_report counts that must be 0 for the fused text to map back word by word
FUSION_COLLISIONS = ("roundtrip_errors", "output_types_with_several_sources", "fused_types_also_unchanged")
# flexivize also needs the inflection class to be readable from the surface stem
FLEXIVE_COLLISIONS = (*FUSION_COLLISIONS, "stems_with_several_classes")


def _count_lines(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return len(lines)


def load_parsed(parsed_dir: Path, split: str) -> dict[int, list[Sentence]]:
    """Sentences grouped by 0-based line, from ``<split>.conllu`` or its shards."""
    from .slices import conllu_files  # numeric shard order and a completeness check

    files = conllu_files(parsed_dir, split)
    by_line: dict[int, list[tuple[int, Sentence]]] = defaultdict(list)
    for f in files:
        for s in read_conllu(f):
            li, k = int(s.meta["line"]), int(s.meta.get("sent", 0))
            if any(k == j for j, _ in by_line[li]):  # e.g. two shards that both parsed a boundary line
                raise ValueError(f"duplicate parse of line {li} sentence {k} in {f}")
            by_line[li].append((k, s))
    return {li: [s for _, s in sorted(v, key=lambda x: x[0])] for li, v in by_line.items()}


def render_variant(sents: list[Sentence], variant: Variant, tree_fns: dict) -> str:
    parts = []
    for s in sents:
        for name in variant.tree:
            s = tree_fns[name](s)
        parts.append(render(s))
    text = " ".join(p for p in parts if p)
    for name in variant.text:
        text = TEXT_TRANSFORMS[name](text)
    return text


def not_round_tripping(text: str, before_text: str, variant: Variant) -> bool:
    """True if ``variant``'s (lossless, registered-inverse) text transforms cannot be undone on this line."""
    for name in reversed(variant.text):
        text = TEXT_INVERSES[name](text)
    return text != before_text


def build_variant(variant: Variant, src: Path, parsed: dict[str, dict[int, list[Sentence]]],
                  out_root: Path, tree_fns: dict) -> dict:
    out_dir = out_root / variant.dirname
    out_dir.mkdir(parents=True, exist_ok=True)
    identity = Variant("identity", variant.lang, "control")
    stats = {"variant": variant.name, "lang": variant.lang, "feature": variant.feature,
             "tree_transforms": list(variant.tree), "text_transforms": list(variant.text),
             "note": variant.note, "splits": {}}
    for split in SPLITS:
        n = _count_lines(src / f"{split}.txt")
        by_line = parsed[split]
        lines, changed, missing, n_bytes, n_words, lossy = [], 0, 0, 0, 0, 0
        lossless = bool(variant.text) and all(t in TEXT_INVERSES for t in variant.text)
        for i in range(n):
            sents = by_line.get(i)
            if not sents:
                missing += 1
                lines.append("")
                continue
            text = render_variant(sents, variant, tree_fns)
            if "\n" in text:
                raise ValueError(f"newline in rendered line {i}")
            if text != render_variant(sents, identity, tree_fns):
                changed += 1
            if lossless and not_round_tripping(text, render_variant(sents, replace(variant, text=()), tree_fns),
                                               variant):
                lossy += 1
            lines.append(text)
            n_bytes += len(text.encode("utf-8"))
            n_words += len(text.split())
        (out_dir / f"{split}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        stats["splits"][split] = {"lines": n, "lines_changed_vs_identity": changed,
                                  "lines_missing_parse": missing, "utf8_bytes": n_bytes,
                                  "whitespace_words": n_words}
        if lossless:  # registered lossless (prereg H4): every line must invert, or the build fails
            stats["splits"][split]["lines_not_round_tripping"] = lossy
            if lossy:
                raise ValueError(f"{variant.dirname} {split}: {lossy} lines do not round-trip through "
                                 f"{'+'.join(variant.text)}; it is registered as lossless")
    if "fusionalize" in variant.tree:  # prereg H2b: rule coverage and the injectivity check
        from .fusion import corpus_report

        stats["fusion"] = {split: corpus_report(s for ss in parsed[split].values() for s in ss)
                           for split in SPLITS}
    if "flexivize" in variant.tree:  # R1-2: class keyed on the surface stem, so as injective as fusionalize
        from .fusion import corpus_report

        stats["flexive"] = {split: corpus_report((s for ss in parsed[split].values() for s in ss), flexive=True)
                            for split in SPLITS}
    for split in SPLITS:
        ids = src / f"{split}_ids.txt"
        if ids.exists():
            shutil.copyfile(ids, out_dir / f"{split}_ids.txt")
    (out_dir / "cf_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
    for key, name, checks in (("fusion", "fusionalize", FUSION_COLLISIONS), ("flexive", "flexivize", FLEXIVE_COLLISIONS)):
        if key not in stats:
            continue
        bad = {split: {k: r[k] for k in checks if r[k]} for split, r in stats[key].items()}
        bad = {split: v for split, v in bad.items() if v}
        if bad and key == "fusion":  # H2b's primary tables are registered bijective: any collision fails the build
            raise ValueError(f"{variant.dirname}: {name} is not injective on this corpus: {bad}")
        if key == "flexive":
            stats["flexive_lossless"] = not bad
            (out_dir / "cf_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
        if bad:
            # flexive is an H2b secondary: on the real Turkish Bible it has a few type collisions, so it is built,
            # marked not lossless in cf_stats.json, and reported as such (awaiting a pre-registration ruling)
            stats[f"{key}_lossless"] = False
            stats[f"{key}_losses"] = bad
            (out_dir / "cf_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
            warnings.warn(f"{variant.dirname}: {name} is not injective on this corpus: {bad}", stacklevel=2)
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", required=True, help="base language: eng or hin")
    ap.add_argument("--src", required=True, type=Path, help="source dir with {train,dev,test}.txt and their *_ids.txt")
    ap.add_argument("--parsed", required=True, type=Path, help="dir with the CoNLL-U parse of --src")
    ap.add_argument("--out-root", required=True, type=Path, help="usually data/processed/bible")
    ap.add_argument("--variants", default="all", help="comma-separated variant names, or 'all'")
    args = ap.parse_args(argv)

    variants = variants_for(args.lang)
    if args.variants != "all":
        wanted = set(args.variants.split(","))
        unknown = wanted - {v.name for v in variants}
        if unknown:
            ap.error(f"unknown variants for {args.lang}: {sorted(unknown)}")
        variants = [v for v in variants if v.name in wanted]

    from .slices import check_parse_meta

    check_parse_meta(args.parsed, SPLITS, args.src)  # one parser version and source text in every shard
    parsed = {split: load_parsed(args.parsed, split) for split in SPLITS}
    tree_fns = dict(TRANSFORMS)
    if any("gender_remove" in v.tree for v in variants):
        # corpus-attested masculine forms, learned from the training split only
        tree_fns["gender_remove"] = GenderRemover().fit(s for ss in parsed["train"].values() for s in ss)
    for v in variants:
        stats = build_variant(v, args.src, parsed, args.out_root, tree_fns)
        if "gender_remove" in v.tree:
            audit = {split: audit_gender_remove((s for ss in parsed[split].values() for s in ss),
                                                tree_fns["gender_remove"]) for split in SPLITS}
            stats["gender_remove_audit"] = audit
            path = args.out_root / v.dirname / "cf_stats.json"
            path.write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")
            print(f"{v.dirname}: residual feminine forms {audit['train']['residual_feminine']}/"
                  f"{audit['train']['agreement_targets']} train agreement targets", file=sys.stderr)
        tr = stats["splits"]["train"]
        print(f"{v.dirname}: {tr['lines_changed_vs_identity']}/{tr['lines']} train lines changed",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
