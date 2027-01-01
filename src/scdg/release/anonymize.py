"""Build an anonymous copy of the repository for double-blind review.

Copies the files git tracks (no history, no untracked files), drops excluded paths and
``<!-- anon:remove -->`` blocks, applies the ordered replacements in ``release/anon_terms.txt``, and
swaps this repository's own commit hashes (searchable, so they lead to the named repository) for stable
pseudonyms. It then scans every file name and byte of the result and fails if an identity pattern, one of
those hashes, an email address or an archive it cannot look inside survives. ``check_pdf`` runs the same
scan over a built PDF.
"""

from __future__ import annotations

import hashlib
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
    "tests/test_paper_arxiv.py",  # these three need paper/
    "tests/test_paper_integrate.py",
    "tests/test_paper_tables.py",
    "docs/index.html",  # the public results website (names the authors and repo)
    "docs/grammar.html",
    "docs/languages.html",
    "docs/scale.html",
    "docs/checks.html",
    "docs/methods.html",
    "docs/data/",
    "docs/assets/",
    "docs/.nojekyll",
    "docs/README.md",
    "release/ANONYMOUS_MIRROR.md",  # internal notes about the named repository and preprint
    "release/CHECKLIST.md",
    "logs/",  # machine and runner names; gzip files cannot be scanned
    "handoff/",  # named handoff and collaborator zips (the scan cannot read archives)
)
REMOVE = re.compile(r"^[ \t]*<!-- anon:remove -->.*?<!-- anon:end -->[ \t]*\n?", re.DOTALL | re.MULTILINE)
HEX = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")
GIT_SHA = re.compile(r'"git_sha"\s*:\s*"([0-9a-f]{7,40})')
ARCHIVES = {".gz", ".zip", ".tar", ".bz2", ".xz", ".zst", ".npz", ".pdf"}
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


def own_commits(repo: Path, files: list[str]) -> set[str]:
    """7-character prefixes of this repository's commits: its history, plus the ``git_sha`` of every run
    record (which covers shallow clones and squash-merged branches)."""
    try:
        log = subprocess.check_output(["git", "rev-list", "--all"], cwd=repo, stderr=subprocess.DEVNULL)
        shas = set(log.decode().split())
    except (OSError, subprocess.CalledProcessError):
        shas = set()
    for rel in files:
        if rel.endswith((".json", ".jsonl")) and (repo / rel).is_file():
            shas.update(GIT_SHA.findall((repo / rel).read_text(encoding="utf-8", errors="replace")))
    return {s[:7] for s in shas}


def _pseudonym(token: str) -> str:
    return hashlib.sha256(b"anon:" + token[:7].encode()).hexdigest()[: len(token)]


def redact_commits(text: str, commits: set[str]) -> tuple[str, int]:
    count = 0

    def swap(m: re.Match) -> str:
        nonlocal count
        if m.group()[:7] not in commits:
            return m.group()
        count += 1
        return _pseudonym(m.group())

    return HEX.sub(swap, text), count


def anonymize(repo: str | Path, out: str | Path, terms_path: str | Path, *, extra_exclude: tuple[str, ...] = (),
              files: list[str] | None = None, make_zip: bool = True) -> Report:
    repo, out = Path(repo), Path(out)
    if out.exists():
        shutil.rmtree(out)
    terms = load_terms(terms_path)
    rep = Report()
    files = files if files is not None else tracked_files(repo)
    commits = own_commits(repo, files)
    for rel in files:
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
            text = REMOVE.sub("", text)
            for rx, new, pat in terms:
                text, n = rx.subn(new, text)
                if n:
                    rep.replaced[pat] = rep.replaced.get(pat, 0) + n
            text, n = redact_commits(text, commits)
            if n:
                rep.replaced["own commit hash"] = rep.replaced.get("own commit hash", 0) + n
            dst.write_text(text, encoding="utf-8")
        rep.files += 1
    rep.leaks = scan(out, terms, commits)
    if make_zip and not rep.leaks:
        zpath = out.with_suffix(".zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(out))
        rep.zip_bytes = zpath.stat().st_size
    return rep


def _raw(terms):
    return [(re.compile(rx.pattern.encode(), re.IGNORECASE), pat) for rx, _, pat in terms]


def scan_bytes(data: bytes, rel: str, terms, commits: set[str] = frozenset()) -> list[str]:
    leaks = [f"{rel}: still contains {pat!r}" for rx, pat in _raw(terms) if rx.search(data)]
    for m in EMAIL.findall(data):
        if m.lower() not in EMAIL_OK and not m.lower().endswith(b"@example.com"):
            leaks.append(f"{rel}: email address {m.decode(errors='replace')}")
    for tok in HEX.findall(data.decode("utf-8", errors="replace")):
        if tok[:7] in commits:
            leaks.append(f"{rel}: commit hash {tok}")
    return leaks


def scan(root: Path, terms, commits: set[str] = frozenset()) -> list[str]:
    leaks = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        leaks += [f"{rel}: file name contains {pat!r}" for rx, pat in _raw(terms) if rx.search(rel.encode())]
        if p.suffix.lower() in ARCHIVES:
            leaks.append(f"{rel}: archive or PDF that the scan cannot read; exclude it")
        leaks += scan_bytes(p.read_bytes(), rel, terms, commits)
    return leaks


def check_pdf(pdf: str | Path, repo: str | Path, terms_path: str | Path) -> list[str]:
    """Scan a built PDF's text, metadata and link targets (needs poppler's pdftotext and pdfinfo)."""
    repo, pdf = Path(repo), str(pdf)
    data = b"".join(subprocess.check_output(cmd) for cmd in (
        ["pdftotext", pdf, "-"], ["pdfinfo", pdf], ["pdfinfo", "-url", pdf]))
    # pdftotext wraps long URLs, so also look with the line breaks taken out.
    joined = data.replace(b"-\n", b"-").replace(b"/\n", b"/")
    commits = own_commits(repo, tracked_files(repo))
    return sorted(set(scan_bytes(data + joined, Path(pdf).name, load_terms(terms_path), commits)))
