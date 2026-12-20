"""Crossmodal-3600 (XM3600): 3,600 geographically diverse images, each captioned *natively*
(not translated) in 36 languages, usually two captions per image. It is the study's main
non-translated test: same stimulus, language-internal wording.

Source: https://google.github.io/crossmodal-3600/ (annotations CC BY 4.0, Google LLC).
``captions.zip`` holds ``captions.jsonl``; each line has ``image/key`` and one object per language
code with a ``caption`` list.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from .common import download, nfc, read_jsonl, sha256, update_manifest, write_jsonl
from .languages import EvalLanguage

NAME = "xm3600"
CAPTIONS_URL = "https://google.github.io/crossmodal-3600/web-data/captions.zip"


def iter_captions(captions_jsonl_lines, code: str):
    for line in captions_jsonl_lines:
        if not line.strip():
            continue
        rec = json.loads(line)
        entry = rec.get(code)
        if not entry:
            continue
        caps = [nfc(c) for c in entry.get("caption", []) if c and c.strip()]
        if caps:
            yield {"id": rec["image/key"], "captions": caps}


def prepare(raw_dir: Path, out_dir: Path, langs: list[EvalLanguage], zip_path: Path | None = None) -> dict[str, int]:
    raw_dir, out_dir = Path(raw_dir) / NAME, Path(out_dir) / NAME
    zp = Path(zip_path) if zip_path else download(CAPTIONS_URL, raw_dir / "captions.zip")
    with zipfile.ZipFile(zp) as z:
        name = next(n for n in z.namelist() if n.endswith("captions.jsonl"))
        lines = z.read(name).decode("utf-8").splitlines()
    counts = {}
    for l in langs:
        code = l.code(NAME)
        if code:
            rows = sorted(iter_captions(lines, code), key=lambda r: r["id"])
            counts[l.iso639_3] = write_jsonl(out_dir / f"{l.iso639_3}.jsonl", rows)
    update_manifest(out_dir.parent, NAME, {"source": CAPTIONS_URL, "files": {zp.name: sha256(zp)},
                                           "counts": counts})
    return counts


def load(processed_dir: Path, iso: str) -> list[dict]:
    return list(read_jsonl(Path(processed_dir) / NAME / f"{iso}.jsonl"))
