"""MultiBLiMP 1.0: grammatical/ungrammatical minimal pairs for subject-verb agreement (number,
person, gender) in 101 languages, built from Universal Dependencies treebanks and UniMorph.
A model passes a pair when it gives the grammatical sentence lower surprisal.

Source: https://huggingface.co/datasets/jumelet/multiblimp (CC BY 4.0), file ``<iso>/data.tsv``.
Paper: Jumelet, Weissweiler and Bisazza (TACL 2026), https://arxiv.org/abs/2504.02768
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from .common import (download, hf_file_url, hf_resolve_revision, hf_token, nfc, read_jsonl,
                     sha256, update_manifest, write_jsonl)
from .languages import EvalLanguage

NAME = "multiblimp"
REPO = "jumelet/multiblimp"


def read_tsv(path: Path) -> list[dict]:
    csv.field_size_limit(sys.maxsize)
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    out = []
    for i, r in enumerate(rows):
        out.append({
            "id": i,
            "good": nfc(r["sen"]),
            "bad": nfc(r["wrong_sen"]),
            "phenomenon": r.get("phenomenon", ""),
            "feature": f"{r.get('grammatical_feature', '')}>{r.get('ungrammatical_feature', '')}",
        })
    return out


def prepare(raw_dir: Path, out_dir: Path, langs: list[EvalLanguage], revision: str = "main") -> dict[str, int]:
    raw_dir, out_dir = Path(raw_dir) / NAME, Path(out_dir) / NAME
    token = hf_token()
    sha = hf_resolve_revision(REPO, revision, token)
    counts, files = {}, {}
    for l in langs:
        code = l.code(NAME)
        if not code:
            continue
        rel = f"{code}/data.tsv"
        p = download(hf_file_url(REPO, rel, sha), raw_dir / sha[:12] / rel, token)
        files[rel] = sha256(p)
        counts[l.iso639_3] = write_jsonl(out_dir / f"{l.iso639_3}.jsonl", read_tsv(p))
    update_manifest(out_dir.parent, NAME, {"source": f"https://huggingface.co/datasets/{REPO}",
                                           "revision": sha, "files": files, "counts": counts})
    return counts


def load(processed_dir: Path, iso: str) -> list[dict]:
    return list(read_jsonl(Path(processed_dir) / NAME / f"{iso}.jsonl"))
