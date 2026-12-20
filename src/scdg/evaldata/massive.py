"""MASSIVE 1.1: about 16.5k virtual-assistant commands per locale (train 11,514 / dev 2,033 /
test 2,974), localised from English by professional translators, labelled with 60 intents.
Items share an ``id`` across locales, so test utterances are parallel content.

Source: https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz
(CC BY 4.0, Amazon). Also on Hugging Face as AmazonScience/massive.
"""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

from .common import download, nfc, read_jsonl, sha256, update_manifest, write_jsonl
from .languages import EvalLanguage

NAME = "massive"
URL = "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz"


def normalise(row: dict) -> dict:
    return {"id": int(row["id"]), "split": row["partition"], "text": nfc(row["utt"]),
            "intent": row["intent"], "scenario": row["scenario"]}


def prepare(raw_dir: Path, out_dir: Path, langs: list[EvalLanguage], tar_path: Path | None = None) -> dict[str, int]:
    raw_dir, out_dir = Path(raw_dir) / NAME, Path(out_dir) / NAME
    tgz = Path(tar_path) if tar_path else download(URL, raw_dir / "amazon-massive-dataset-1.1.tar.gz")
    counts = {}
    with tarfile.open(tgz) as tar:
        for l in langs:
            code = l.code(NAME)
            if not code:
                continue
            f = tar.extractfile(f"1.1/data/{code}.jsonl")
            rows = [normalise(json.loads(x)) for x in f.read().decode("utf-8").splitlines() if x.strip()]
            rows.sort(key=lambda r: (r["split"], r["id"]))
            counts[l.iso639_3] = write_jsonl(out_dir / f"{l.iso639_3}.jsonl", rows)
    update_manifest(out_dir.parent, NAME, {"source": URL, "files": {tgz.name: sha256(tgz)}, "counts": counts})
    return counts


def load(processed_dir: Path, iso: str, split: str = "test") -> list[dict]:
    return [r for r in read_jsonl(Path(processed_dir) / NAME / f"{iso}.jsonl") if r["split"] == split]
