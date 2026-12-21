"""Script-only variants that need no parse: romanized Arabic and tone-stripped Vietnamese.

Linguist review Q33/Q34 (Dec 21): ``arb-cf-romanize`` is the secondary controlled script pair
(same Semitic text, Latin letters), ``vie-cf-notone`` the supplementary written-tone
counterfactual. No parse is involved, so the control is the natural corpus itself
(``data/processed/bible/<lang>/``): the text differs only by the character mapping.

    python -m scdg.counterfactual.textvariants --lang arb --src data/processed/bible/arb \\
        --out-root data/processed/bible
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from .script import ar_romanize, vi_strip_tones

TEXT_ONLY_VARIANTS = {
    "arb": {"romanize": ar_romanize},
    "vie": {"notone": vi_strip_tones},
}
SPLITS = ("train", "test")


def build(lang: str, src: Path, out_root: Path, names: list[str] | None = None) -> dict:
    out = {}
    for name, fn in TEXT_ONLY_VARIANTS[lang].items():
        if names and name not in names:
            continue
        d = out_root / f"{lang}-cf-{name}"
        d.mkdir(parents=True, exist_ok=True)
        stats = {"variant": name, "lang": lang, "text_transforms": [fn.__name__], "control": lang, "splits": {}}
        for split in SPLITS:
            lines = (src / f"{split}.txt").read_text(encoding="utf-8").split("\n")
            if lines and lines[-1] == "":
                lines.pop()
            new = [fn(x) for x in lines]
            (d / f"{split}.txt").write_text("\n".join(new) + "\n", encoding="utf-8")
            stats["splits"][split] = {
                "lines": len(new),
                "lines_changed": sum(a != b for a, b in zip(lines, new)),
                "utf8_bytes_source": sum(len(x.encode()) for x in lines),
                "utf8_bytes_variant": sum(len(x.encode()) for x in new),
            }
        if (src / "test_ids.txt").exists():
            shutil.copyfile(src / "test_ids.txt", d / "test_ids.txt")
        (d / "cf_stats.json").write_text(json.dumps(stats, indent=2) + "\n")
        out[name] = stats
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", required=True, choices=sorted(TEXT_ONLY_VARIANTS))
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--out-root", required=True, type=Path)
    ap.add_argument("--variants", default="", help="comma-separated names (default: all for --lang)")
    args = ap.parse_args(argv)
    stats = build(args.lang, args.src, args.out_root, [v for v in args.variants.split(",") if v] or None)
    for name, st in stats.items():
        tr = st["splits"]["train"]
        print(f"{args.lang}-cf-{name}: {tr['lines_changed']}/{tr['lines']} train lines changed", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
