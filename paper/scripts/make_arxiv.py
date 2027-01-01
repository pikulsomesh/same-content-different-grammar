#!/usr/bin/env python3
"""Build the arXiv source bundle from a finished local build of the paper.

    python scripts/make_arxiv.py            # final bundle: arxiv.tar.gz (refuses drafts and placeholder figures)
    python scripts/make_arxiv.py --draft    # test bundle: arxiv-draft.tar.gz (same checks, guards relaxed)

Run from paper/ after `latexmk -pdf main.tex` (the Makefile does both). The bundle holds:

* main.tex, flattened: every \\input{...} expanded, the bibliography (main.bbl) inlined in place of
  \\bibliography, every comment removed, and \\pdfoutput=1 on the first line;
* only the files pdflatex actually read (from main.fls): generated tables and figure files, with
  comments stripped from .tex files. Unused figures, the .bib, REVIEW notes, the NeurIPS checklist,
  scripts and READMEs never enter it.

Checks follow arXiv's TeX submission rules (info.arxiv.org/help/submit_tex.html, checked Dec 21 2026;
arXiv builds with TeX Live 2025 by default): figures only PDF/PNG/JPEG for pdflatex, no hidden files,
no build leftovers (.aux/.log/.out/.pdf of main), safe file names, no image over 34 megapixels, and a
total size well under arXiv's upload limit. The bundle is then compiled on its own in a scratch
directory (pdflatex twice, no BibTeX) and must give the same page count with no undefined references.

Final-mode guards (skipped by --draft): main.tex must say \\draftfalse, figures/source.tex must say
\\simfigsfalse (no simulated placeholder figures), and \\date must not use \\today, which changes
whenever arXiv rebuilds the PDF.
"""

from __future__ import annotations

import argparse
import io
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_log

MAIN = "main"
FIGURE_EXTS = {".pdf", ".png", ".jpg", ".jpeg"}
TEXT_EXTS = {".tex", ".sty", ".cls", ".bst", ".clo", ".def", ".cfg"}
BUILD_LEFTOVERS = {".aux", ".log", ".out", ".toc", ".lof", ".lot", ".dvi", ".ps", ".fls", ".fdb_latexmk",
                   ".blg", ".synctex.gz", ".bib"}
SAFE_NAME = re.compile(r"^[A-Za-z0-9_+\-.,=/]+$")
MAX_BYTES = 10 * 2**20  # stay far under arXiv's upload limit (50 MB); a bigger bundle means a bloated figure
MAX_MEGAPIXELS = 34  # arXiv warns above this from Feb 2026

INPUT_RE = re.compile(r"(?<![@A-Za-z])\\input\{([^}]+)\}")
BIBLIO_RE = re.compile(r"^[ \t]*\\bibliography\{[^}]*\}[ \t]*$", re.MULTILINE)
BIBSTYLE_RE = re.compile(r"^[ \t]*\\bibliographystyle\{[^}]*\}[ \t]*\n", re.MULTILINE)
COMMENT_RE = re.compile(r"(?<!\\)((?:\\\\)*)%.*$")


class BundleError(Exception):
    pass


def strip_comments(text: str) -> str:
    """Remove TeX comments without changing the typeset output.

    A line that is only a comment is dropped (its % already swallowed the newline). A trailing comment
    after content becomes a bare % so the line end still produces no space. Escaped \\% is kept.
    Lines inside verbatim-like environments are left alone.
    """
    out = []
    in_verb = False
    for line in text.split("\n"):
        if re.search(r"\\begin\{(verbatim|lstlisting|minted|comment)\*?\}", line):
            in_verb = True
        if in_verb:
            out.append(line)
            if re.search(r"\\end\{(verbatim|lstlisting|minted|comment)\*?\}", line):
                in_verb = False
            continue
        m = COMMENT_RE.search(line)
        if not m:
            out.append(line)
            continue
        head = line[: m.start()] + m.group(1)
        if head.strip() == "":
            continue
        out.append(head + "%")
    return "\n".join(out)


def flatten(root: Path, name: str, seen: tuple[str, ...] = (), expanded: set[str] | None = None) -> str:
    """Return root/name.tex with every \\input{...} expanded recursively (comments removed first).

    Paths (relative to root) of the expanded files are added to `expanded`.
    """
    path = root / (name if name.endswith(".tex") else name + ".tex")
    if expanded is not None:
        expanded.add(path.relative_to(root).as_posix())
    if not path.is_file():
        raise BundleError(f"\\input{{{name}}}: {path} not found")
    if str(path) in seen:
        raise BundleError(f"\\input cycle at {path}")
    text = strip_comments(path.read_text(encoding="utf-8"))

    def repl(m: re.Match) -> str:
        body = flatten(root, m.group(1), seen + (str(path),), expanded).rstrip("\n")
        tail = m.group(0)[m.group(0).index("}") + 1:]
        if tail.rstrip(" \t") == "\n" and body and not body.endswith("%"):
            # A real "\input{x}" at a line end gives two spaces in a paragraph: the file's last line end and the
            # \input line's own. "{} %" keeps the second, so line breaks match the local build exactly.
            return body + "\n{} %\n"
        return body + "\n"

    # The \input's own line end is consumed with it: the inlined body already ends in one newline, and a
    # second one would make a blank line, i.e. a paragraph break the real \input never produces (an
    # \input in the middle of a paragraph, as in the abstract, would otherwise split it).
    # A bare % right after the \input (kept by strip_comments) goes with it too: there the real \input yields only
    # the body's own final line end, which the inlined body keeps.
    return re.sub(INPUT_RE.pattern + r"[ \t]*%?\n?", repl, text)


def inline_bbl(text: str, bbl: str) -> str:
    if not BIBLIO_RE.search(text):
        raise BundleError("main.tex has no \\bibliography{...} line to replace with main.bbl")
    text = BIBSTYLE_RE.sub("", text)
    return BIBLIO_RE.sub(lambda _: bbl.rstrip("\n"), text, count=1)


def recorded_inputs(root: Path) -> list[str]:
    """Relative paths of the files pdflatex read, from main.fls (latexmk records it)."""
    fls = root / f"{MAIN}.fls"
    if not fls.is_file():
        raise BundleError(f"{fls} missing: build the paper first (make)")
    files: set[str] = set()
    for line in fls.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("INPUT "):
            continue
        p = line[6:].strip()
        if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
            continue  # TeX Live's own files
        p = p.removeprefix("./")
        if p.startswith(f"{MAIN}.") or p == f"{MAIN}.tex":
            continue
        files.add(p)
    return sorted(files)


def png_size(data: bytes) -> tuple[int, int] | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    return None


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return w, h
        seg = struct.unpack(">H", data[i + 2 : i + 4])[0]
        i += 2 + seg
    return None


def final_guards(root: Path) -> list[str]:
    """Reasons the paper is not ready for a final arXiv bundle (empty list when it is)."""
    problems = []
    main = (root / f"{MAIN}.tex").read_text(encoding="utf-8")
    code = strip_comments(main)
    if re.search(r"\\newif\\ifdraft\s*\\drafttrue", code) or re.search(r"^\s*\\drafttrue", code, re.MULTILINE):
        problems.append("main.tex still sets \\drafttrue (draft markers allowed); switch to \\draftfalse")
    source = root / "figures" / "source.tex"
    if not source.is_file() or "\\simfigsfalse" not in strip_comments(source.read_text(encoding="utf-8")):
        problems.append("figures still show simulated placeholder data (figures/source.tex is not "
                        "\\simfigsfalse); run `make figures-real`")
    m = re.search(r"\\date\{([^}]*)\}", code)
    if m and "\\today" in m.group(1):
        problems.append("\\date uses \\today, which changes every time arXiv rebuilds the PDF; give a fixed date")
    return problems


def collect(root: Path) -> dict[str, bytes]:
    """Map archive path -> bytes for the bundle."""
    bbl = root / f"{MAIN}.bbl"
    if not bbl.is_file():
        raise BundleError(f"{bbl} missing: build the paper first (make)")
    expanded: set[str] = set()
    main_tex = flatten(root, f"{MAIN}.tex", expanded=expanded)
    main_tex = inline_bbl(main_tex, bbl.read_text(encoding="utf-8"))
    main_tex = "\\pdfoutput=1\n" + main_tex.lstrip("\n")
    files = {f"{MAIN}.tex": main_tex.encode("utf-8")}
    for rel in recorded_inputs(root):
        if rel in expanded:
            continue  # already flattened into main.tex
        suffix = Path(rel).suffix.lower()
        src = root / rel
        if suffix in TEXT_EXTS:
            files[rel] = strip_comments(src.read_text(encoding="utf-8")).encode("utf-8")
        else:
            files[rel] = src.read_bytes()
    return files


def validate(files: dict[str, bytes]) -> list[str]:
    problems = []
    total = 0
    for rel, data in files.items():
        total += len(data)
        name = Path(rel)
        if any(part.startswith(".") for part in name.parts):
            problems.append(f"{rel}: hidden file (arXiv deletes these at announcement)")
        if not SAFE_NAME.match(rel):
            problems.append(f"{rel}: file name has characters arXiv may rename")
        suffix = name.suffix.lower()
        if rel.endswith(".synctex.gz") or suffix in BUILD_LEFTOVERS:
            problems.append(f"{rel}: build leftover or .bib, must not be uploaded")
        elif suffix not in FIGURE_EXTS and suffix not in TEXT_EXTS:
            problems.append(f"{rel}: type {suffix or '(none)'} is not a pdflatex source or figure format")
        if suffix in {".eps", ".ps", ".gif", ".svg", ".tif", ".tiff"}:
            problems.append(f"{rel}: pdflatex on arXiv takes only PDF, PNG or JPEG figures")
        if suffix == ".pdf" and b"/JavaScript" in data:
            problems.append(f"{rel}: PDF contains JavaScript (arXiv rejects it)")
        size = png_size(data) if suffix == ".png" else jpeg_size(data) if suffix in {".jpg", ".jpeg"} else None
        if size and size[0] * size[1] > MAX_MEGAPIXELS * 1_000_000:
            problems.append(f"{rel}: {size[0]}x{size[1]} is over {MAX_MEGAPIXELS} megapixels")
        if suffix in TEXT_EXTS:
            if data.decode("utf-8") != strip_comments(data.decode("utf-8")):
                problems.append(f"{rel}: still has comments")
    main = files[f"{MAIN}.tex"].decode("utf-8")
    if re.search(r"\\bibliography\{", main):
        problems.append("main.tex still calls \\bibliography (the .bbl should be inlined)")
    if re.search(r"\\usepackage\[[^\]]*(dvips|pdftex|dvipdfm|xetex)[^\]]*\]\{(hyperref|graphicx|graphics)\}", main):
        problems.append("driver option passed to graphicx/hyperref (arXiv asks not to)")
    if total > MAX_BYTES:
        problems.append(f"bundle sources are {total / 2**20:.1f} MB, over the {MAX_BYTES / 2**20:.0f} MB budget")
    return problems


def write_tar(files: dict[str, bytes], out: Path) -> None:
    with tarfile.open(out, "w:gz", format=tarfile.GNU_FORMAT) as tar:
        for rel in sorted(files):
            info = tarfile.TarInfo(rel)
            info.size = len(files[rel])
            info.mtime = 0
            info.mode = 0o644
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(files[rel]))


def pages_in(log: str) -> int | None:
    m = re.search(r"Output written on \S+ \((\d+) pages?", check_log._unwrap(log))
    return int(m.group(1)) if m else None


def test_compile(out: Path, root: Path, overfull_pt: float) -> list[str]:
    """Unpack the bundle alone and compile it the way arXiv does (pdflatex, .bbl given, no BibTeX)."""
    if shutil.which("pdflatex") is None:
        return ["pdflatex not found: cannot test-compile the bundle"]
    problems = []
    with tempfile.TemporaryDirectory(prefix="arxiv-check-") as tmp:
        with tarfile.open(out) as tar:
            tar.extractall(tmp, filter="data")
        for _ in range(3):
            proc = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{MAIN}.tex"],
                                  cwd=tmp, capture_output=True, text=True, errors="replace", check=False)
            if proc.returncode != 0:
                tail = "\n".join(proc.stdout.splitlines()[-25:])
                return [f"bundle does not compile on its own:\n{tail}"]
        log = Path(tmp, f"{MAIN}.log").read_text(encoding="latin-1")
        fails, _ = check_log.check(log, overfull_pt)
        problems += [f"bundle build: {f}" for f in fails]
        orig = root / f"{MAIN}.log"
        if orig.is_file():
            a, b = pages_in(orig.read_text(encoding="latin-1")), pages_in(log)
            if a is not None and a != b:
                problems.append(f"bundle builds {b} pages, local build has {a}")
            else:
                print(f"bundle compiles alone: {b} pages, same as the local build")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--draft", action="store_true", help="allow draft markers and simulated figures (test bundle)")
    ap.add_argument("--root", type=Path, default=HERE.parent, help="paper directory (default: paper/)")
    ap.add_argument("--out", type=Path, help="output tarball (default: arxiv.tar.gz, or arxiv-draft.tar.gz)")
    ap.add_argument("--overfull-pt", type=float, default=5.0)
    ap.add_argument("--no-compile", action="store_true", help="skip the stand-alone test compile")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    out = args.out or root / ("arxiv-draft.tar.gz" if args.draft else "arxiv.tar.gz")

    if not args.draft:
        guards = final_guards(root)
        if guards:
            print("Refusing to build the final arXiv bundle:", file=sys.stderr)
            for g in guards:
                print(f"  - {g}", file=sys.stderr)
            print("(`make arxiv-draft` builds a test bundle without these guards.)", file=sys.stderr)
            return 2
    try:
        files = collect(root)
    except BundleError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    problems = validate(files)
    if problems:
        for p in problems:
            print(f"FAIL: {p}", file=sys.stderr)
        return 1
    out.unlink(missing_ok=True)
    write_tar(files, out)
    if not args.no_compile:
        problems = test_compile(out, root, args.overfull_pt)
        if problems:
            for p in problems:
                print(f"FAIL: {p}", file=sys.stderr)
            out.unlink(missing_ok=True)
            return 1
    size = out.stat().st_size
    print(f"wrote {out.name}: {len(files)} files, {size / 2**20:.2f} MB compressed"
          + (" (DRAFT: not for submission)" if args.draft else ""))
    for rel in sorted(files):
        print(f"  {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
