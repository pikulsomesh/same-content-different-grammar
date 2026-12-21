"""Dependency-parse a verse-per-line corpus with Stanza and write CoNLL-U.

Each verse may hold several sentences. Every sentence block carries ``# line = <0-based line>`` and
``# sent = <k>`` so the builder can put verses back together line by line. Parsing is the slow
step (CPU: roughly 10-30 minutes per Bible per language), so it can be split into shards and run
in parallel; the builder reads all shards.

    python -m scdg.counterfactual.parse --lang eng \\
        --src data/processed/bible/eng --out data/processed/conllu/bible/eng [--shard 0/4]

Stanza (Qi et al. 2020) models are trained on Universal Dependencies treebanks: English EWT and
Hindi HDTB by default. Model files download from Hugging Face on first use.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import pickle
import subprocess
import sys
import time
from pathlib import Path

from .sentence import Sentence, Word, format_conllu, mark_sentence_initial

STANZA_LANG = {"eng": "en", "hin": "hi", "tur": "tr"}
PROCESSORS = {"en": "tokenize,mwt,pos,lemma,depparse", "hi": "tokenize,pos,lemma,depparse",
              "tr": "tokenize,mwt,pos,lemma,depparse"}
SPLITS = ("train", "dev", "test")


@contextlib.contextmanager
def legacy_stanza_checkpoints():
    """Let ``torch.load`` read Stanza's own pre-zip checkpoints (e.g. the Turkish IMST MWT model).

    torch >= 2.6 loads with ``weights_only=True``, which refuses the old pickle format. Only files
    inside the Stanza resources directory (downloaded by Stanza itself) get the fallback.
    """
    import torch
    from stanza.resources.common import DEFAULT_MODEL_DIR

    orig = torch.load
    model_dir = Path(DEFAULT_MODEL_DIR).resolve()

    def load(f, *args, **kwargs):
        try:
            return orig(f, *args, **kwargs)
        except pickle.UnpicklingError:
            # only Stanza's own downloads (never an arbitrary pickle): recent torch (2.16)
            # refuses Stanza's pre-zip checkpoints under weights_only=True (torch 2.9.1 loads them)
            if not isinstance(f, (str, Path)) or model_dir not in Path(f).resolve().parents:
                raise
            kwargs["weights_only"] = False
            return orig(f, *args, **kwargs)

    torch.load = load
    try:
        yield
    finally:
        torch.load = orig


def make_pipeline(lang: str, use_gpu: bool = False, **kwargs):
    import stanza  # imported lazily: the transforms themselves do not need it

    code = STANZA_LANG.get(lang, lang)
    stanza.download(code, processors=PROCESSORS.get(code, "tokenize,pos,lemma,depparse"), verbose=False)
    with legacy_stanza_checkpoints():
        return stanza.Pipeline(
            code, processors=PROCESSORS.get(code, "tokenize,pos,lemma,depparse"),
            use_gpu=use_gpu, verbose=False, download_method=None, **kwargs,
        )


def _misc_dict(misc: str | None) -> dict[str, str]:
    out = {}
    for item in (misc or "").split("|"):
        if "=" in item:
            k, v = item.split("=", 1)
            out[k] = v
    return out


def stanza_sentence_to_sentence(ssent, meta: dict[str, str]) -> Sentence:
    """Convert a ``stanza.Sentence`` into our :class:`Sentence` (multi-word tokens are flattened)."""
    words: list[Word] = []
    for tok in ssent.tokens:
        spaces = getattr(tok, "spaces_after", None)
        if spaces is None:
            tok_space = _misc_dict(getattr(tok, "misc", None)).get("SpaceAfter") != "No"
        else:
            tok_space = spaces != ""
        for j, w in enumerate(tok.words):
            last = j == len(tok.words) - 1
            words.append(Word(
                id=int(w.id), form=w.text, lemma=w.lemma or "_", upos=w.upos or "_", xpos=w.xpos or "_",
                feats=_misc_dict(w.feats), head=int(w.head or 0), deprel=w.deprel or "dep",
                orig_id=int(w.id), space_after=tok_space if last else False,
            ))
    for i in range(1, len(words)):
        words[i].space_before = words[i - 1].space_after
    sent = Sentence(words, dict(meta))
    sent.validate()
    return mark_sentence_initial(sent)


def parse_lines(nlp, lines: list[str], first_index: int = 0, batch_size: int = 64):
    """Yield parsed sentences for ``lines`` (line numbers start at ``first_index``)."""
    import stanza

    for b in range(0, len(lines), batch_size):
        chunk = lines[b:b + batch_size]
        idx = [first_index + b + i for i, t in enumerate(chunk) if t.strip()]
        docs = [stanza.Document([], text=t) for t in chunk if t.strip()]
        if not docs:
            continue
        docs = nlp(docs)
        for li, doc in zip(idx, docs):
            for k, s in enumerate(doc.sentences):
                yield stanza_sentence_to_sentence(s, {"line": str(li), "sent": str(k), "text": s.text})


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit() -> str | None:
    """Commit of the checkout that holds this code (or $GITHUB_SHA), None outside a git checkout."""
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent,
                             capture_output=True, text=True, check=True, timeout=30)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return os.environ.get("GITHUB_SHA")


def parse_file(nlp, src: Path, out: Path, shard: tuple[int, int] = (0, 1)) -> dict:
    lines = src.read_text(encoding="utf-8").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    k, n = shard
    size = -(-len(lines) // n)
    lo, hi = k * size, min(len(lines), (k + 1) * size)
    t0 = time.time()
    count = 0
    with open(out, "w", encoding="utf-8") as f:
        for sent in parse_lines(nlp, lines[lo:hi], first_index=lo):
            f.write(format_conllu(sent))
            f.write("\n")
            count += 1
    return {"src": str(src), "src_sha256": file_sha256(src), "lines": [lo, hi], "sentences": count,
            "seconds": round(time.time() - t0, 1)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", required=True, help="ISO 639-3 code (eng, hin) or a Stanza code")
    ap.add_argument("--src", required=True, type=Path, help="directory with train.txt, dev.txt and test.txt")
    ap.add_argument("--out", required=True, type=Path, help="output directory for CoNLL-U files")
    ap.add_argument("--splits", default=",".join(SPLITS))
    ap.add_argument("--shard", default="0/1", help="k/n: parse the k-th of n contiguous line ranges")
    ap.add_argument("--gpu", action="store_true")
    args = ap.parse_args(argv)

    k, n = (int(x) for x in args.shard.split("/"))
    if not 0 <= k < n:
        ap.error("--shard must be k/n with 0 <= k < n")
    args.out.mkdir(parents=True, exist_ok=True)
    nlp = make_pipeline(args.lang, use_gpu=args.gpu)
    import stanza
    import torch

    # stanza, torch and src_sha256 must agree across shards: the builders refuse a mixed parse
    meta = {"lang": args.lang, "stanza": stanza.__version__, "torch": torch.__version__,
            "git_commit": git_commit(), "processors": PROCESSORS.get(STANZA_LANG.get(args.lang, args.lang)),
            "shard": args.shard, "files": []}
    for split in args.splits.split(","):
        suffix = "" if n == 1 else f".{k}-of-{n}"
        out = args.out / f"{split}{suffix}.conllu"
        info = parse_file(nlp, args.src / f"{split}.txt", out, (k, n))
        meta["files"].append(info)
        print(json.dumps(info), file=sys.stderr)
    (args.out / f"parse_meta{'' if n == 1 else f'.{k}-of-{n}'}.json").write_text(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
