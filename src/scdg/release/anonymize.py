"""Build an anonymous copy of the repository for double-blind review.

Copies the files git tracks (no history, no untracked files), applies the ordered replacements in
``release/anon_terms.txt``, drops excluded paths, then scans every byte of the result and fails if any
identity pattern, a GitHub/Hugging Face namespace that is not anonymous, or an email address survives.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

EXCLUDE = (
    "release/anon_terms.txt",  # lists the identity strings themselves
    "CITATION.cff",
    "paper/",  # the named arXiv source; the anonymous PDF is submitted separately
)
EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EMAIL_OK = {b"noreply@anthropic.com", b"anonymous@example.org"}
MAX_ZIP_BYTES = 100 * 1024 * 1024  # NeurIPS supplementary material limit


@dataclass
class Report:
    files: int = 0
    replaced: dict[str, int] = field(default_factory=dict)
    leaks: list[str] = field(default_factory=list)
    zip_bytes: int = 0


def load_terms(path: str | Path) -> list[tuple[re.Pattern, str, str]]:
    terms = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        pat, _, rep = (x.strip() for x in line.partition("=>"))
        rx = pat if any(c in pat for c in "[]+*") else re.escape(pat)
        terms.append((re.compile(rx, re.IGNORECASE), rep, pat))
    return terms


def tracked_files(repo: Path) -> list[str]:
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=repo)
    return [p for p in out.decode().split("\0") if p]


def _excluded(rel: str, extra: tuple[str, ...]) -> bool:
    return any(rel == e or (e.endswith("/") and rel.startswith(e)) for e in EXCLUDE + extra)


def anonymize(repo: str | Path, out: str | Path, terms_path: str | Path, *, extra_exclude: tuple[str, ...] = (),
              files: list[str] | None = None, make_zip: bool = True) -> Report:
    repo, out = Path(repo), Path(out)
    if out.exists():
        shutil.rmtree(out)
    terms = load_terms(terms_path)
    rep = Report()
    for rel in files if files is not None else tracked_files(repo):
        if _excluded(rel, extra_exclude):
            continue
        src, dst = repo / rel, out / rel
        if not src.is_file():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = src.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            dst.write_bytes(data)  # binary: copied as is, still scanned below
        else:
            for rx, new, pat in terms:
                text, n = rx.subn(new, text)
                if n:
                    rep.replaced[pat] = rep.replaced.get(pat, 0) + n
            dst.write_text(text, encoding="utf-8")
        rep.files += 1
    rep.leaks = scan(out, terms)
    if make_zip and not rep.leaks:
        zpath = out.with_suffix(".zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(out))
        rep.zip_bytes = zpath.stat().st_size
    return rep


def scan(root: Path, terms) -> list[str]:
    leaks = []
    raw = [(re.compile(rx.pattern.encode(), re.IGNORECASE), pat) for rx, _, pat in terms]
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        data = p.read_bytes()
        rel = p.relative_to(root)
        for rx, pat in raw:
            if rx.search(data):
                leaks.append(f"{rel}: still contains {pat!r}")
        for m in EMAIL.findall(data):
            if m.lower() not in EMAIL_OK and not m.lower().endswith(b"@example.com"):
                leaks.append(f"{rel}: email address {m.decode(errors='replace')}")
    return leaks
