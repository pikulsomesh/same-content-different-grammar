"""Counterfactual variants of nested size slices: the UN English scale counterfactual (prereg H1b).

The UN arm writes nested training slices (``train_5MB`` ⊂ ``train_50MB`` ⊂ ``train_500MB``) plus
``valid`` and ``test``, each in original corpus order, with ``ids/<split>.tsv`` giving the source
line of every output line (``data/un/prepare_un_slices.py``). Only the largest slice and the two
held-out splits are parsed; a smaller slice's lines are picked out of the largest one's stream by
source line, so every size gets byte-identical renderings of the same sentences.

    python -m scdg.counterfactual.parse --lang eng --src data/processed/un/en \\
        --out data/processed/conllu/un/en --splits train_500MB,valid,test [--shard k/n]
    python -m scdg.counterfactual.slices --src data/processed/un/en --ids data/processed/un/ids \\
        --parsed data/processed/conllu/un/en --out-root data/processed/un

Output: ``<out-root>/eng-cf-<variant>/<split>.txt`` for every split (same line order as the source
slice), ``cf_stats.json`` in each variant directory, and ``<out-root>/eng-cf-handcheck/<split>.tsv``
with a seeded random sample of sentences (source, identity and each variant) for the hand check.
Variants are rendered with exactly the code path of the Bible counterfactuals
(:func:`scdg.counterfactual.build.render_variant`).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import random
import re
import sys
import warnings
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from .build import render_variant
from .registry import TRANSFORMS, Variant
from .sentence import Sentence, read_conllu

# H1b: verb-final X-O-V relinearization vs the parse-relinearize identity control (confirmatory primary),
# S-O-V-X and the consistent_head_final stack (secondary), the graded local-shuffle positive control
# (p = 1, 0.25, 0.1) and the parse-noise control. Names and stacks are fixed here so they cannot drift.
H1B_VARIANTS: dict[str, tuple[str, ...]] = {
    "identity": (),
    "xov": ("verb_final",),  # H1b primary (second review C1): verb-final X-O-V
    "sov": ("sov",),  # secondary: S-O-V-X (obliques stay after the verb); also H4 prediction 1
    "consistent_head_final": ("case_pron", "head_final", "sov"),  # case_pron: confirmatory case (prereg §5 H4)
    "localshuffle": ("localshuffle",),  # positive control (reviewer C4, PR 30), dose p = 1
    "localshuffle_p25": ("localshuffle_p25",),  # graded positive control (second review C2)
    "localshuffle_p10": ("localshuffle_p10",),
    "parsenoise": ("parsenoise",),  # parse-noise control (second review C3)
}
HANDCHECK_N = 100
HANDCHECK_SEED = 20261221
_SHARD = re.compile(r"\.(\d+)-of-(\d+)\.conllu$")


def conllu_files(parsed_dir: Path, split: str) -> list[Path]:
    """``<split>.conllu`` or its shards in shard order (numeric, so shard 10 follows shard 9)."""
    single = parsed_dir / f"{split}.conllu"
    if single.exists():
        return [single]
    shards = [p for p in parsed_dir.glob(f"{split}.*-of-*.conllu") if _SHARD.search(p.name)]
    if not shards:
        raise FileNotFoundError(f"no parse for split {split!r} in {parsed_dir}")
    shards.sort(key=lambda p: int(_SHARD.search(p.name).group(1)))
    totals = {int(_SHARD.search(p.name).group(2)) for p in shards}
    if len(totals) != 1 or len(shards) != totals.pop():
        raise FileNotFoundError(f"incomplete shard set for {split!r} in {parsed_dir}: {[p.name for p in shards]}")
    return shards


PARSER_KEYS = ("stanza", "torch")  # must be equal in every shard's parse_meta


def _shard_of(p: Path) -> str:
    m = _SHARD.search(p.name)
    return f"{m.group(1)}/{m.group(2)}" if m else "0/1"


def check_parse_meta(parsed_dir: Path, splits: tuple[str, ...] | list[str], src: Path | None = None) -> dict:
    """Refuse a parse whose shards were made by different parser versions or from different source text.

    Every shard of every split needs its ``parse_meta[.k-of-n].json`` (written by
    :mod:`scdg.counterfactual.parse`); the Stanza and torch versions must be the same in all of them,
    and so must the sha256 of each split's source file, which must also equal ``src/<split>.txt``
    when ``src`` is given. A parse with no parse_meta at all (hand-made fixtures) is allowed with a
    warning. Returns a summary for cf_stats.json.
    """
    metas: dict[str, dict] = {}
    for p in sorted(parsed_dir.glob("parse_meta*.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        metas[m.get("shard", "0/1")] = m
    if not metas:
        warnings.warn(f"no parse_meta*.json in {parsed_dir}: parser versions and source hashes not checked",
                      stacklevel=2)
        return {"checked": False}
    needed = {_shard_of(f) for split in splits for f in conllu_files(parsed_dir, split)}
    missing = sorted(needed - set(metas))
    if missing:
        raise ValueError(f"parse_meta missing for shards {missing} in {parsed_dir}")
    used = [metas[k] for k in sorted(needed)]
    summary: dict = {"checked": True}
    for key in PARSER_KEYS:
        # shards parsed before parse_meta recorded a field (e.g. the running #99 parse) carry None: they are
        # compared on the fields they do record; the per-line text check in iter_parsed still guards alignment
        vals = {m.get(key) for m in used if m.get(key) is not None}
        if len(vals) > 1:
            raise ValueError(f"parse shards in {parsed_dir} mix {key} versions: {sorted(map(str, vals))}")
        summary[key] = vals.pop() if vals else None
    summary["git_commits"] = sorted({m.get("git_commit") or "unknown" for m in used})
    summary["src_sha256"] = {}
    for split in splits:
        shas = {f.get("src_sha256") for m in used for f in m.get("files", [])
                if Path(f["src"]).name == f"{split}.txt" and f.get("src_sha256")}
        if len(shas) > 1:
            raise ValueError(f"parse shards of {split} were made from different source files: {sorted(map(str, shas))}")
        sha = shas.pop() if shas else None
        if sha is None:
            warnings.warn(f"parse_meta in {parsed_dir} has no src_sha256 for {split} (older parse); "
                          "relying on the per-line text check", stacklevel=2)
        elif src is not None:
            from .parse import file_sha256

            if file_sha256(src / f"{split}.txt") != sha:
                raise ValueError(f"{src / f'{split}.txt'} is not the file that was parsed (sha256 differs)")
        summary["src_sha256"][split] = sha
    for key in PARSER_KEYS:
        if summary[key] is None:
            warnings.warn(f"parse_meta in {parsed_dir} does not record the {key} version (older parse)", stacklevel=2)
    return summary


def iter_lines(files: list[Path]) -> Iterator[tuple[int, list[Sentence]]]:
    """Stream (line, sentences) groups; sentences of one line are consecutive in the parse.

    A (line, sent) pair that occurs twice (e.g. two shards that both parsed a boundary line) fails:
    the sentence would otherwise be written twice into its line.
    """
    cur, group, sents = None, [], set()
    for f in files:
        for s in read_conllu(f):
            li = int(s.meta["line"])
            k = int(s.meta.get("sent", 0))
            if (li, k) in sents:
                raise ValueError(f"duplicate parse of line {li} sentence {k} in {f}")
            sents.add((li, k))
            if li != cur:
                if group:
                    yield cur, group
                if cur is not None and li < cur:
                    raise ValueError(f"parse lines out of order in {f}: {li} after {cur}")
                cur, group = li, []
            group.append(s)
    if group:
        yield cur, group


def _squash(text: str) -> str:
    return "".join(text.split())


def _parsed_text(sents: list[Sentence]) -> str:
    return "".join(_squash(s.meta.get("text", "")) for s in sents)


def check_parse_text(i: int, text: str, sents: list[Sentence] | str, split: str) -> None:
    """The parsed sentences of a line must cover exactly the source line (whitespace aside).

    ``sents`` may also be the already squashed parsed text (as the parallel renderer returns it).
    """
    parsed = sents if isinstance(sents, str) else _parsed_text(sents)
    if parsed != _squash(text):
        raise ValueError(f"{split} line {i}: parsed sentence text does not match the source line "
                         f"(parse {parsed[:80]!r}, source {_squash(text)[:80]!r})")


Rendered = tuple[int, str, dict[str, str]]  # (line, squashed parsed text, variant -> rendering)


def _render_groups(groups: Iterator[tuple[int, list[Sentence]]], variants: dict[str, tuple[str, ...]],
                   lang: str) -> Iterator[Rendered]:
    vobjs = {name: Variant(name, lang, "h1b", tree=stack) for name, stack in variants.items()}
    for li, sents in groups:
        yield li, _parsed_text(sents), {name: render_variant(sents, v, TRANSFORMS) for name, v in vobjs.items()}


def _render_file(job: tuple[Path, Path, dict[str, tuple[str, ...]], str]) -> Path:
    """Worker: render every line of one parse shard into a gzipped JSON-lines file."""
    f, out, variants, lang = job
    with gzip.open(out, "wt", encoding="utf-8", compresslevel=1) as w:
        for rec in _render_groups(iter_lines([f]), variants, lang):
            w.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return out


def iter_rendered(files: list[Path], variants: dict[str, tuple[str, ...]], lang: str = "eng",
                  jobs: int = 1) -> Iterator[Rendered]:
    """Render every parsed line of ``files`` (in order) in every variant.

    With ``jobs > 1`` the shards are rendered in parallel worker processes (one shard per task,
    results streamed back in shard order through temporary files); the output is identical to
    ``jobs == 1`` because every transform is a deterministic function of the sentence.
    A line that occurs in two shards fails as a duplicate parse, as in :func:`iter_lines`.
    """
    if jobs <= 1 or len(files) <= 1:
        yield from _render_groups(iter_lines(files), variants, lang)
        return
    prev, prev_file = None, None
    with TemporaryDirectory(prefix="h1b-render-") as tmp, ProcessPoolExecutor(jobs) as pool:
        tasks = [(f, Path(tmp) / f"{k:05d}.jsonl.gz", dict(variants), lang) for k, f in enumerate(files)]
        for f, out in zip(files, pool.map(_render_file, tasks)):
            with gzip.open(out, "rt", encoding="utf-8") as r:
                for row in r:
                    li, text, rendered = json.loads(row)
                    if prev is not None and li <= prev:
                        if li == prev:
                            raise ValueError(f"duplicate parse of line {li} in {f} (also in {prev_file})")
                        raise ValueError(f"parse lines out of order in {f}: {li} after {prev}")
                    prev, prev_file = li, f
                    yield li, text, rendered
            out.unlink()


def read_source_lines(ids_tsv: Path) -> list[int]:
    with open(ids_tsv, encoding="utf-8") as f:
        rows = csv.DictReader(f, delimiter="\t")
        return [int(r["source_line"]) for r in rows]


def build(src: Path, ids_dir: Path, parsed: Path, out_root: Path, lang: str = "eng",
          largest: str = "train_500MB", smaller: tuple[str, ...] = ("train_5MB", "train_50MB"),
          heldout: tuple[str, ...] = ("valid", "test"), variants: dict[str, tuple[str, ...]] | None = None,
          handcheck_n: int = HANDCHECK_N, seed: int = HANDCHECK_SEED, jobs: int = 1) -> dict:
    variants = dict(variants or H1B_VARIANTS)
    if "identity" not in variants:
        raise ValueError("the identity control must be built alongside every variant")
    for stack in variants.values():
        unknown = [t for t in stack if t not in TRANSFORMS]
        if unknown:
            raise KeyError(f"unknown transforms {unknown}")
    parser = check_parse_meta(parsed, (largest, *heldout), src)
    out_dirs = {name: out_root / f"{lang}-cf-{name}" for name in variants}
    for d in out_dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    hc_dir = out_root / f"{lang}-cf-handcheck"
    hc_dir.mkdir(parents=True, exist_ok=True)

    # which source lines each smaller slice holds; they must all be inside the largest slice
    big_src = read_source_lines(ids_dir / f"{largest}.tsv")
    big_set = set(big_src)
    members = {}
    for s in smaller:
        lines = read_source_lines(ids_dir / f"{s}.tsv")
        if not set(lines) <= big_set:
            raise ValueError(f"{s} is not nested in {largest}")
        members[s] = set(lines)

    stats = {name: {"variant": name, "lang": lang, "tree_transforms": list(stack),
                    "parser_and_code": "scdg.counterfactual (same path as the Bible arm)", "parser": parser,
                    "splits": {}}
             for name, stack in variants.items()}
    all_splits = [largest, *smaller, *heldout]
    split_lines: dict[str, list[int]] = {largest: big_src, **{s: read_source_lines(ids_dir / f"{s}.tsv")
                                                              for s in (*smaller, *heldout)}}
    rng = random.Random(seed)
    sample = {s: set(rng.sample(split_lines[s], min(handcheck_n, len(split_lines[s])))) for s in all_splits}
    counts = {s: {"lines": 0, "missing_parse": 0, **{f"changed_{v}": 0 for v in variants if v != "identity"}}
              for s in all_splits}
    handcheck: dict[str, list[dict]] = {s: [] for s in all_splits}

    def emit(split_targets, srcline, text, rendered, writers):
        for t in split_targets:
            c = counts[t]
            c["lines"] += 1
            if rendered is None:
                c["missing_parse"] += 1  # empty source line (parse.py skips it); otherwise build fails above
            for name in variants:
                writers[t][name].write((rendered or {}).get(name, "") + "\n")
                if name != "identity" and rendered is not None and rendered[name] != rendered["identity"]:
                    c[f"changed_{name}"] += 1
            if srcline in sample[t] and rendered is not None:
                handcheck[t].append({"source_line": srcline, "source": text, **rendered})

    with ExitStack() as es:
        writers = {t: {name: es.enter_context(open(out_dirs[name] / f"{t}.txt", "w", encoding="utf-8", newline="\n"))
                       for name in variants} for t in all_splits}
        for split in (largest, *heldout):
            src_text = es.enter_context(open(src / f"{split}.txt", encoding="utf-8", newline="\n"))
            groups = iter_rendered(conllu_files(parsed, split), variants, lang, jobs)
            nxt = next(groups, None)
            for i, srcline in enumerate(split_lines[split]):
                text = src_text.readline().rstrip("\n")
                rendered = None
                if nxt is not None and nxt[0] == i:
                    check_parse_text(i, text, nxt[1], split)
                    rendered = nxt[2]
                    nxt = next(groups, None)
                elif text.strip():  # only an empty source line may lack a parse (parse.py skips those)
                    raise ValueError(f"{split} line {i} (source line {srcline}) has no parse; "
                                     "a shard is missing lines")
                targets = [split] + ([s for s in smaller if srcline in members[s]] if split == largest else [])
                emit(targets, srcline, text, rendered, writers)
            if src_text.readline():
                raise ValueError(f"{split}.txt has more lines than ids/{split}.tsv")
            if nxt is not None:
                raise ValueError(f"parse of {split} has lines beyond the source ({nxt[0]})")

    for s in all_splits:
        if counts[s]["lines"] != len(split_lines[s]):
            raise ValueError(f"{s}: wrote {counts[s]['lines']} lines, expected {len(split_lines[s])}")
    for name in variants:
        for s in all_splits:
            c = counts[s]
            entry = {"lines": c["lines"], "lines_missing_parse": c["missing_parse"]}
            if name != "identity":
                entry["lines_changed_vs_identity"] = c[f"changed_{name}"]
                entry["share_changed"] = round(c[f"changed_{name}"] / max(1, c["lines"]), 4)
            stats[name]["splits"][s] = entry
        (out_dirs[name] / "cf_stats.json").write_text(json.dumps(stats[name], indent=2) + "\n")
    names = list(variants)
    for s, rows in handcheck.items():
        rows.sort(key=lambda r: r["source_line"])
        with open(hc_dir / f"{s}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["source_line", "source", *names] + [f"ok_{n}" for n in names if n != "identity"] + ["notes"])
            for r in rows:
                w.writerow([r["source_line"], r["source"], *[r[n] for n in names]]
                           + ["" for n in names if n != "identity"] + [""])
    return {name: stats[name] for name in names}


def summary_table(stats: dict) -> str:
    """Markdown table: share of sentences changed per variant and split."""
    names = [n for n in stats if n != "identity"]
    splits = list(stats["identity"]["splits"])
    out = ["| split | lines | " + " | ".join(names) + " |", "| --- | --- |" + " --- |" * len(names)]
    for s in splits:
        row = [s, str(stats["identity"]["splits"][s]["lines"])]
        row += [f"{stats[n]['splits'][s]['share_changed']:.1%}" for n in names]
        out.append("| " + " | ".join(row) + " |")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, type=Path, help="slice dir of the base language, e.g. data/processed/un/en")
    ap.add_argument("--ids", required=True, type=Path, help="ids dir with <split>.tsv (source_line, doc_id)")
    ap.add_argument("--parsed", required=True, type=Path, help="CoNLL-U of the largest slice and held-out splits")
    ap.add_argument("--out-root", required=True, type=Path)
    ap.add_argument("--lang", default="eng", help="output prefix: <lang>-cf-<variant> (analysis reads eng-cf-*)")
    ap.add_argument("--largest", default="train_500MB")
    ap.add_argument("--smaller", default="train_5MB,train_50MB")
    ap.add_argument("--heldout", default="valid,test")
    ap.add_argument("--handcheck", type=int, default=HANDCHECK_N)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1,
                    help="worker processes rendering parse shards in parallel (default: all cores)")
    args = ap.parse_args(argv)
    stats = build(args.src, args.ids, args.parsed, args.out_root, lang=args.lang, largest=args.largest,
                  smaller=tuple(s for s in args.smaller.split(",") if s),
                  heldout=tuple(s for s in args.heldout.split(",") if s), handcheck_n=args.handcheck,
                  jobs=args.jobs)
    print(summary_table(stats), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
