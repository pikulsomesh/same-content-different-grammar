"""Belebele: 900 four-way multiple-choice reading-comprehension questions over FLORES-200 passages,
parallel across 122 language variants.

Source: https://huggingface.co/datasets/facebook/belebele (CC BY-SA 4.0), file ``data/<code>.jsonl``.
Because the passages come from FLORES, Belebele and FLORES+ share text; both are evaluation-only.
"""

from __future__ import annotations

from pathlib import Path

from .common import (download, hf_file_url, hf_resolve_revision, hf_token, nfc, read_jsonl,
                     sha256, update_manifest, write_jsonl)
from .languages import EvalLanguage

NAME = "belebele"
REPO = "facebook/belebele"


def normalise(row: dict) -> dict:
    return {
        # link + question_number identifies the same item in every language
        "id": f"{row['link']}#{row['question_number']}",
        "passage": nfc(row["flores_passage"]),
        "question": nfc(row["question"]),
        "choices": [nfc(row[f"mc_answer{i}"]) for i in range(1, 5)],
        "answer": int(row["correct_answer_num"]) - 1,  # 0-based
    }


def prepare(raw_dir: Path, out_dir: Path, langs: list[EvalLanguage], revision: str = "main") -> dict[str, int]:
    raw_dir, out_dir = Path(raw_dir) / NAME, Path(out_dir) / NAME
    token = hf_token()
    sha = hf_resolve_revision(REPO, revision, token)
    counts, files = {}, {}
    for l in langs:
        code = l.code(NAME)
        if not code:
            continue
        rel = f"data/{code}.jsonl"
        p = download(hf_file_url(REPO, rel, sha), raw_dir / sha[:12] / rel, token)
        files[rel] = sha256(p)
        rows = sorted((normalise(r) for r in read_jsonl(p)), key=lambda r: r["id"])
        counts[l.iso639_3] = write_jsonl(out_dir / f"{l.iso639_3}.jsonl", rows)
    update_manifest(out_dir.parent, NAME, {"source": f"https://huggingface.co/datasets/{REPO}",
                                           "revision": sha, "files": files, "counts": counts})
    return counts


def load(processed_dir: Path, iso: str) -> list[dict]:
    return list(read_jsonl(Path(processed_dir) / NAME / f"{iso}.jsonl"))
