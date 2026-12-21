"""Downloading with checksums, plus small JSONL helpers. Standard library only."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Iterable, Iterator

HF = "https://huggingface.co"


# Same cleaning as the Bible training text (data/bible/prepare_bible.py normalize): invisible layout
# marks the models never saw in training would otherwise cost bits in Burmese, Thai and RTL scripts.
_STRIP = dict.fromkeys(map(ord, "\u200b\ufeff\u200e\u200f"))
_WS = re.compile(r"\s+")


def nfc(text: str) -> str:
    """Normalize an evaluation string exactly like the training text: NFC, drop ZWSP/BOM/LRM/RLM,
    collapse whitespace runs, strip ends."""
    return _WS.sub(" ", unicodedata.normalize("NFC", text).translate(_STRIP)).strip()


def hf_token() -> str | None:
    for var in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"):
        if os.environ.get(var):
            return os.environ[var]
    p = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "token"
    return p.read_text().strip() if p.exists() else None


def _open(url: str, token: str | None):
    req = urllib.request.Request(url, headers={"User-Agent": "scdg-eval/0.1"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    return urllib.request.urlopen(req, timeout=120)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, dest: Path, token: str | None = None, overwrite: bool = False) -> Path:
    """Download ``url`` to ``dest`` atomically; skip if it already exists."""
    dest = Path(dest)
    if dest.exists() and not overwrite:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with _open(url, token) as r, tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
            shutil.copyfileobj(r, tmp)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403) and url.startswith(HF):
            raise PermissionError(
                f"{url}: HTTP {e.code}. This dataset is gated: accept its terms on huggingface.co "
                "and set HF_TOKEN (or run `huggingface-cli login`)."
            ) from e
        raise
    os.replace(tmp.name, dest)
    return dest


def hf_resolve_revision(repo: str, revision: str = "main", token: str | None = None) -> str:
    """Resolve a branch name to the commit sha, so downloads can be pinned and recorded."""
    with _open(f"{HF}/api/datasets/{repo}/revision/{revision}", token) as r:
        return json.load(r)["sha"]


def hf_file_url(repo: str, path: str, revision: str) -> str:
    return f"{HF}/datasets/{repo}/resolve/{revision}/{path}"


def read_jsonl(path: Path | str) -> Iterator[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def write_jsonl(path: Path | str, rows: Iterable[dict]) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def update_manifest(out_dir: Path, dataset: str, entry: dict) -> None:
    """Record source URL, revision and checksums of what was prepared."""
    path = Path(out_dir) / "manifest.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    data[dataset] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
