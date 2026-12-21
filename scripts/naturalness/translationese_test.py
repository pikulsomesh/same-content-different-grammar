"""Translation-vs-native classifier on a labelled, paired set of texts (brief §8e).

Input: JSONL with ``item`` (spec or sentence id shared by both versions), ``label`` (0 = from-spec or
native, 1 = translated from English) and ``text``. Optionally adds Goldfish bits per byte and log
length as extra features (``--goldfish-lang``).

    python scripts/naturalness/translationese_test.py --input pairs/deu.jsonl --out results/translationese/deu.json \
        [--goldfish-lang deu] [--n-perm 200]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from scdg.naturalness.translationese import translationese_test


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--goldfish-lang", help="add Goldfish bits/byte and log length as features")
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    recs = [json.loads(line) for line in open(args.input, encoding="utf-8") if line.strip()]
    texts = [r["text"] for r in recs]
    labels = [int(r["label"]) for r in recs]
    groups = [str(r["item"]) for r in recs]
    extra = None
    if args.goldfish_lang:
        from scdg.naturalness.goldfish import GoldfishScorer
        from scdg.naturalness.scoring import score_texts

        scores = score_texts(GoldfishScorer.for_language(args.goldfish_lang), texts)
        extra = np.array([[s.bits_per_byte, math.log1p(s.n_bytes)] for s in scores])
    res = translationese_test(texts, labels, groups, extra_features=extra, n_splits=args.folds,
                              n_perm=args.n_perm, seed=args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    d = res.as_dict()
    d.update(input=args.input, goldfish_features=bool(extra is not None))
    out.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    print(f"items={res.n_items} acc={res.accuracy:.3f} auc={res.auc:.3f} "
          f"[{res.auc_ci[0]:.3f}, {res.auc_ci[1]:.3f}] p={res.perm_p:.3f} flagged={res.flagged}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
