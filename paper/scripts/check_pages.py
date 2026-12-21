#!/usr/bin/env python3
"""Check that the main text of a built paper ends within a page limit.

    python scripts/check_pages.py neurips.aux [--max-pages 9]

The main text ends at \\label{maintext:end} (placed after the Limitations section). The label's page
must not exceed --max-pages. Exit 0 if it fits, 1 if it is too long, 2 if the label is missing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LABEL = "maintext:end"
NEWLABEL = re.compile(r"\\newlabel\{" + re.escape(LABEL) + r"\}\{\{[^{}]*\}\{(\d+)\}")


def end_page(aux_text: str) -> int | None:
    m = NEWLABEL.search(aux_text)
    return int(m.group(1)) if m else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("aux", type=Path)
    ap.add_argument("--max-pages", type=int, default=9)
    args = ap.parse_args(argv)
    page = end_page(args.aux.read_text(encoding="latin-1"))
    if page is None:
        print(f"{args.aux}: no \\label{{{LABEL}}}; cannot find the end of the main text", file=sys.stderr)
        return 2
    if page > args.max_pages:
        print(f"{args.aux}: main text ends on page {page}, over the {args.max_pages}-page limit", file=sys.stderr)
        return 1
    print(f"{args.aux}: main text ends on page {page} (limit {args.max_pages})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
