"""FLORES+ (the maintained successor of FLORES-200): the same 2,009 English Wikimedia sentences,
professionally translated. We score the ``devtest`` split (1,012 sentences); ``dev`` (997) stays
untouched for anything that needs tuning.

Source: https://huggingface.co/datasets/openlanguagedata/flores_plus (CC BY-SA 4.0, gated).
Terms on the card: do not re-host it where crawlers can reach it, and keep it out of training data.
Fallback: the frozen FLORES-200 tarball (``source="flores200"``), which uses older codes.
"""

from __future__ import annotations

import tarfile
from pathlib import Path

from .common import (download, hf_file_url, hf_resolve_revision, hf_token, nfc, read_jsonl,
                     sha256, update_manifest, write_jsonl)
from .languages import EvalLanguage

NAME = "flores_plus"
REPO = "openlanguagedata/flores_plus"
FLORES200_URL = "https://dl.fbaipublicfiles.com/nllb/flores200_dataset.tar.gz"
# FLORES+ renamed a few codes; FLORES-200 still uses the old ones.
FLORES200_CODES = {"cmn_Hans": "zho_Hans", "gug_Latn": "grn_Latn", "fil_Latn": "tgl_Latn"}
SPLITS = ("dev", "devtest")


def _read_hf_file(path: Path) -> list[dict]:
    if path.suffix == ".jsonl":
        return list(read_jsonl(path))
    import pyarrow.parquet as pq  # optional; only older FLORES+ revisions ship parquet

    return pq.read_table(path).to_pylist()


def _normalise(rows: list[dict], split: str) -> list[dict]:
    rows = sorted(rows, key=lambda r: int(r["id"]))
    return [{"id": int(r["id"]), "split": split, "text": nfc(r["text"]),
             "domain": r.get("domain"), "topic": r.get("topic")} for r in rows]


def prepare(raw_dir: Path, out_dir: Path, langs: list[EvalLanguage], revision: str = "main",
            source: str = "flores_plus") -> dict[str, int]:
    raw_dir, out_dir = Path(raw_dir) / NAME, Path(out_dir) / NAME
    todo = [l for l in langs if l.code(NAME)]
    counts: dict[str, int] = {}
    files: dict[str, str] = {}
    if source == "flores200":
        tgz = download(FLORES200_URL, raw_dir / "flores200_dataset.tar.gz")
        files[tgz.name] = sha256(tgz)
        with tarfile.open(tgz) as tar:
            for l in todo:
                code = FLORES200_CODES.get(l.code(NAME), l.code(NAME))
                rows = []
                for split in SPLITS:
                    member = tar.extractfile(f"flores200_dataset/{split}/{code}.{split}")
                    lines = member.read().decode("utf-8").splitlines()
                    rows += [{"id": i + 1, "split": split, "text": nfc(t)} for i, t in enumerate(lines)]
                counts[l.iso639_3] = write_jsonl(out_dir / f"{l.iso639_3}.jsonl", rows)
        entry = {"source": FLORES200_URL, "files": files}
    else:
        token = hf_token()
        sha = hf_resolve_revision(REPO, revision, token)
        for l in todo:
            code = l.code(NAME)
            rows = []
            for split in SPLITS:
                last_err = None
                for ext in (".jsonl", ".parquet"):
                    rel = f"{split}/{code}{ext}"
                    try:
                        p = download(hf_file_url(REPO, rel, sha), raw_dir / sha[:12] / rel, token)
                        break
                    except PermissionError:
                        raise
                    except Exception as e:  # e.g. 404 for the other extension
                        last_err = e
                else:
                    raise RuntimeError(f"FLORES+ {code} {split}: {last_err}")
                files[rel] = sha256(p)
                rows += _normalise(_read_hf_file(p), split)
            counts[l.iso639_3] = write_jsonl(out_dir / f"{l.iso639_3}.jsonl", rows)
        entry = {"source": f"https://huggingface.co/datasets/{REPO}", "revision": sha, "files": files}
    entry["counts"] = counts
    update_manifest(out_dir.parent, NAME, entry)
    return counts


def load(processed_dir: Path, iso: str, split: str = "devtest") -> list[dict]:
    rows = [r for r in read_jsonl(Path(processed_dir) / NAME / f"{iso}.jsonl") if r["split"] == split]
    return sorted(rows, key=lambda r: r["id"])
