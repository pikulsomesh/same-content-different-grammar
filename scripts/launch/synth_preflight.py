#!/usr/bin/env python3
"""Check an assembled synthetic corpus before 300 training jobs read it, and make it trainable under the frozen
recipe without truncation.

    python scripts/launch/synth_preflight.py data/processed/synth [--config configs/bible.yaml] [--check-only]

Checks, in order (exit 1 on the first three):

1. every language of ``data/bible/selection.csv`` has ``{train,dev,test}.txt`` and ``*_ids.txt``;
2. every language has the same document ids in the same order in every split (content-identical arm), no empty
   document and no line break inside a document;
3. the corpus manifest lists the same languages;
4. no document is longer than the frozen context (``configs/bible.yaml``: BPE ``block_size`` tokens with the BPE
   tokenizer each run trains on its own training split; ``byte_block_size`` for bytes), counting the separator
   the trainer adds. ``scdg.train`` refuses to truncate in the Bible recipe (prereg section 3), so an over-long
   document would fail every job of its language.

A document that is too long in *any* language under *either* tokenizer is dropped from *every* language and split,
the same rule ``corpus-assemble`` applies to its 6,000-byte cap, so content stays identical across languages. BPE is
retrained after each drop (the tokenizer sees the training split only), until nothing is too long. The drop list goes
to ``<root>/preflight.json`` (or ``--report``) and is printed. ``--langs`` checks a given set of directories
instead, e.g. the counterfactual variants of one base language (scripts/launch/build_synth_cf.sh). Deterministic: the same corpus always loses the same documents.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.config import apply_tokenizer_context, load_config  # noqa: E402
from scdg.data import read_lines  # noqa: E402
from scdg.tokenizers import build_tokenizer  # noqa: E402

SPLITS = ("train", "dev", "test")


def expected_langs(repo: Path) -> list[str]:
    with open(repo / "data/bible/selection.csv", encoding="utf-8", newline="") as f:
        return [r["lang"] for r in csv.DictReader(f) if r.get("lang")]


def load(root: Path, langs: list[str]) -> tuple[dict, dict, list[str]]:
    """{lang: {split: texts}}, {split: ids}, problems."""
    texts, ids, problems = {}, {}, []
    for lang in langs:
        d = root / lang
        texts[lang] = {}
        for sp in SPLITS:
            t, i = d / f"{sp}.txt", d / f"{sp}_ids.txt"
            if not t.exists() or not i.exists():
                problems.append(f"{lang}: missing {t.name if not t.exists() else i.name}")
                continue
            tx, ix = read_lines(t), read_lines(i)
            if tx and tx[-1] == "" and len(tx) == len(ix) + 1:
                tx = tx[:-1]
            if ix and ix[-1] == "":
                ix = ix[:-1]
            if len(tx) != len(ix):
                problems.append(f"{lang}/{sp}: {len(tx)} lines but {len(ix)} ids (a line break inside a document?)")
                continue
            empty = [x for x, y in zip(ix, tx) if not y.strip()]
            if empty:
                problems.append(f"{lang}/{sp}: {len(empty)} empty documents, e.g. {empty[:3]}")
            if sp not in ids:
                ids[sp] = ix
            elif ix != ids[sp]:
                problems.append(f"{lang}/{sp}: document ids differ from {langs[0]} (not content-identical)")
            texts[lang][sp] = tx
    return texts, ids, problems


def too_long(texts: dict, ids: dict, bpe_cfg, byte_cfg) -> dict[str, dict]:
    """{doc id: {lang: [reasons]}} for documents over the context under either tokenizer."""
    over: dict[str, dict] = {}
    byte_T = byte_cfg.model.block_size
    bpe_T = bpe_cfg.model.block_size
    for lang, sp_texts in texts.items():
        tok = build_tokenizer("bpe", sp_texts["train"], bpe_cfg.tokenizer.vocab_size)
        for sp in SPLITS:
            for doc_id, t in zip(ids[sp], sp_texts[sp]):
                nbytes = len(t.encode("utf-8"))
                # the trainer scores [eos, *ids, eos] and needs len - 1 <= block_size
                if nbytes + 1 > byte_T:
                    over.setdefault(doc_id, {}).setdefault(lang, []).append(f"byte {nbytes + 1} > {byte_T}")
            enc = tok.encode_batch(sp_texts[sp]) if hasattr(tok, "encode_batch") else [tok.encode(t) for t in sp_texts[sp]]
            for doc_id, e in zip(ids[sp], enc):
                if len(e) + 1 > bpe_T:
                    over.setdefault(doc_id, {}).setdefault(lang, []).append(f"bpe {len(e) + 1} > {bpe_T}")
    return over


def drop(root: Path, texts: dict, ids: dict, gone: set[str]) -> None:
    for sp in SPLITS:
        keep = [k for k, i in enumerate(ids[sp]) if i not in gone]
        ids[sp] = [ids[sp][k] for k in keep]
        for lang in texts:
            texts[lang][sp] = [texts[lang][sp][k] for k in keep]
            (root / lang / f"{sp}.txt").write_text("".join(t + "\n" for t in texts[lang][sp]), encoding="utf-8",
                                                    newline="\n")
            (root / lang / f"{sp}_ids.txt").write_text("".join(i + "\n" for i in ids[sp]), encoding="utf-8",
                                                        newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default="data/processed/synth")
    ap.add_argument("--config", default="configs/bible.yaml", help="the frozen recipe the synthetic arm trains with")
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--check-only", action="store_true", help="report over-long documents, change nothing")
    ap.add_argument("--max-rounds", type=int, default=5)
    ap.add_argument("--langs", default=None,
                    help="comma-separated language dirs to check together instead of selection.csv (e.g. the "
                         "counterfactual variants of one base: a drop then applies to all of them)")
    ap.add_argument("--report", default="preflight.json", help="file name under root for the drop list")
    a = ap.parse_args(argv)
    root, repo = Path(a.root), Path(a.repo)
    langs = a.langs.split(",") if a.langs else expected_langs(repo)
    texts, ids, problems = load(root, langs)
    mpath = root / "manifest.json"
    if mpath.exists() and not a.langs:
        mlangs = set(json.loads(mpath.read_text()).get("languages") or [])
        if mlangs and mlangs != set(langs):
            problems.append(f"manifest languages differ from selection.csv: missing {sorted(set(langs) - mlangs)}, "
                            f"extra {sorted(mlangs - set(langs))}")
    if problems:
        print("synth preflight FAILED:\n  " + "\n  ".join(problems[:40]))
        return 1
    print(f"synth preflight: {len(langs)} languages aligned; documents train {len(ids['train'])}, "
          f"dev {len(ids['dev'])}, test {len(ids['test'])}")

    bpe_cfg = apply_tokenizer_context(load_config(a.config, {"tokenizer": {"kind": "bpe"}}))
    byte_cfg = apply_tokenizer_context(load_config(a.config, {"tokenizer": {"kind": "byte"}}))
    dropped: dict[str, dict] = {}
    for rnd in range(1, a.max_rounds + 1):
        over = too_long(texts, ids, bpe_cfg, byte_cfg)
        if not over:
            break
        print(f"round {rnd}: {len(over)} documents over the context, e.g. "
              + "; ".join(f"{k}: {next(iter(v.items()))}" for k, v in list(over.items())[:5]))
        if a.check_only:
            return 1
        dropped.update(over)
        drop(root, texts, ids, set(over))
    else:
        print(f"still over the context after {a.max_rounds} rounds")
        return 1
    report = dict(config=a.config, bpe_block_size=bpe_cfg.model.block_size, byte_block_size=byte_cfg.model.block_size,
                  documents={sp: len(ids[sp]) for sp in SPLITS},
                  dropped={k: dict(sorted(v.items())) for k, v in sorted(dropped.items())})
    if not a.check_only:
        (root / a.report).write_text(json.dumps(report, indent=1))
    print(f"synth preflight OK: dropped {len(dropped)} over-long documents in every language; now train "
          f"{len(ids['train'])}, dev {len(ids['dev'])}, test {len(ids['test'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
