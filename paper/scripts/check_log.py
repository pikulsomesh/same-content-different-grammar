#!/usr/bin/env python3
"""Fail a LaTeX build whose log has undefined references or citations, or overfull boxes past a threshold.

    python scripts/check_log.py main.log [--overfull-pt 5]

Exit 0 when the log is clean, 1 otherwise. Every overfull box is listed; only those wider than
--overfull-pt (default 5pt, about the width of a digit at 11pt) fail the check. Underfull boxes are
reported by count but never fail.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

UNDEFINED = [
    re.compile(r"LaTeX Warning: Reference `([^']*)' on page \d+ undefined"),
    re.compile(r"LaTeX Warning: Citation `([^']*)' on page \d+ undefined"),
    re.compile(r"Package natbib Warning: Citation `([^']*)' on page \d+ undefined"),
    re.compile(r"LaTeX Warning: Hyper reference `([^']*)' on page \d+ undefined"),
    re.compile(r"Package cleveref Warning: Reference `([^']*)' on page \d+ undefined"),
]
GLOBAL_FAILS = [
    "There were undefined references",
    "There were undefined citations",
    "There were multiply-defined labels",
]
MULTIPLY = re.compile(r"LaTeX Warning: Label `([^']*)' multiply defined")
OVERFULL = re.compile(r"Overfull \\([hv])box \(([0-9.]+)pt too (?:wide|high)\)(.*)")
UNDERFULL = re.compile(r"Underfull \\[hv]box")


def _unwrap(text: str) -> str:
    """TeX wraps log lines at 79 characters; join wrapped lines so warnings match on one line."""
    out, buf = [], ""
    for line in text.splitlines():
        buf += line
        if len(line) != 79:
            out.append(buf)
            buf = ""
    if buf:
        out.append(buf)
    return "\n".join(out)


def check(log_text: str, overfull_pt: float = 5.0) -> tuple[list[str], list[str]]:
    """Return (failures, notes) for a pdflatex log."""
    text = _unwrap(log_text)
    failures: list[str] = []
    notes: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        for pat in UNDEFINED:
            m = pat.search(line)
            if m and m.group(0) not in seen:
                seen.add(m.group(0))
                failures.append(f"undefined: {m.group(1)} ({line.strip()})")
        m = MULTIPLY.search(line)
        if m:
            failures.append(f"multiply defined label: {m.group(1)}")
        m = OVERFULL.search(line)
        if m:
            width = float(m.group(2))
            msg = f"overfull \\{m.group(1)}box {width:.1f}pt{m.group(3).rstrip()}"
            (failures if width > overfull_pt else notes).append(msg)
    if not failures:  # the summary lines only matter when no specific warning was matched
        failures += [g for g in GLOBAL_FAILS if g in text]
    if "Fatal error" in text or "Emergency stop" in text or "no output PDF file produced" in text:
        failures.append("LaTeX stopped with an error")
    n_under = len(UNDERFULL.findall(text))
    if n_under:
        notes.append(f"{n_under} underfull box(es) (not checked)")
    return failures, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", type=Path)
    ap.add_argument("--overfull-pt", type=float, default=5.0, help="fail on overfull boxes wider than this")
    args = ap.parse_args(argv)
    failures, notes = check(args.log.read_text(encoding="latin-1"), args.overfull_pt)
    for n in notes:
        print(f"note: {n}")
    for f in failures:
        print(f"FAIL: {f}")
    if failures:
        print(f"{args.log}: {len(failures)} problem(s)")
        return 1
    print(f"{args.log}: no undefined references or citations, no overfull box over {args.overfull_pt:g}pt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
