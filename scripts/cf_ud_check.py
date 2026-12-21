"""Run every counterfactual variant on gold Universal Dependencies (UD) trees and report coverage.

Gold trees separate transform behaviour from parser errors. Downloads the UD English EWT and Hindi
HDTB dev files (CC BY-SA 4.0 / CC BY-NC-SA 4.0; used locally, never committed) into a cache dir.

    python scripts/cf_ud_check.py [--cache data/raw/ud] [--examples 3]
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scdg.counterfactual import (
    TEXT_TRANSFORMS,
    TRANSFORMS,
    GenderRemover,
    read_conllu,
    render,
    variants_for,
)

UD = {
    "eng": "https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/master/en_ewt-ud-dev.conllu",
    "hin": "https://raw.githubusercontent.com/UniversalDependencies/UD_Hindi-HDTB/master/hi_hdtb-ud-dev.conllu",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, default=Path("data/raw/ud"))
    ap.add_argument("--examples", type=int, default=2)
    args = ap.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    print("| language | variant | sentences changed | share |\n| --- | --- | --- | --- |")
    examples = []
    for lang, url in UD.items():
        path = args.cache / url.rsplit("/", 1)[1]
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        sents = list(read_conllu(path))
        fns = dict(TRANSFORMS, gender_remove=GenderRemover().fit(sents))
        base = [render(s) for s in sents]
        for v in variants_for(lang):
            outs = []
            for s in sents:
                for name in v.tree:
                    s = fns[name](s)
                text = render(s)
                for name in v.text:
                    text = TEXT_TRANSFORMS[name](text)
                outs.append(text)
            changed = sum(a != b for a, b in zip(outs, base))
            print(f"| {lang} | {v.name} | {changed}/{len(sents)} | {changed / len(sents):.0%} |")
            short = [i for i, s in enumerate(sents) if 6 <= len(s) <= 14 and outs[i] != base[i]]
            for i in short[: args.examples]:
                examples.append(f"{lang}-cf-{v.name}\n  {base[i]}\n  {outs[i]}")
    if examples:
        print("\n" + "\n".join(examples))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
