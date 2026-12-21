"""Which commit a run was trained from, relative to the ``prereg-v1`` tag (prereg sections 3 and 8).

Shared by the loader (``load.py``) and the interim page (``scripts/interim.py``): held-out test-book results count
only for runs trained from the tag or a later commit.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

PREREG_TAG = "prereg-v1"
REPO = Path(__file__).resolve().parents[3]
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def tag_commit(repo: Path, tag: str = PREREG_TAG) -> str | None:
    r = _git(repo, "rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}")
    return r.stdout.strip() or None


def _have_commit(repo: Path, sha: str) -> bool:
    return _git(repo, "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


def descends_from(repo: Path, sha: str, base: str, fetch: bool = True) -> bool | None:
    """True if ``sha`` contains ``base``; None when ``sha`` is not in the repository (after one fetch try)."""
    if not _have_commit(repo, sha) and fetch:
        _git(repo, "fetch", "-q", "--no-tags", "origin", sha)  # branch commits of deleted PR branches
    if not _have_commit(repo, sha):
        return None
    return _git(repo, "merge-base", "--is-ancestor", base, sha).returncode == 0
