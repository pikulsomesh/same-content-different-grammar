"""End-to-end check against real Goldfish checkpoints (needs huggingface.co; run on GitHub runners).

For each language: natural sentences must cost fewer bits per byte than the same sentences with their
words shuffled, and a length-matched FineWeb-2 reference sample must be fetchable and scorable.
"""

from __future__ import annotations

import argparse
import random
import sys

from scdg.naturalness.goldfish import GoldfishScorer, load_model_table
from scdg.naturalness.reference import length_matched_sample, stream_reference_pool
from scdg.naturalness.scoring import score_texts
from scdg.naturalness.summary import summarize_scores

SENTENCES = {
    "eng": [
        "The children walked to school together because the bus did not come this morning.",
        "She opened the window and listened to the rain falling on the roof.",
        "My grandfather planted these apple trees before I was born.",
        "If the weather is good tomorrow, we will go fishing at the lake.",
    ],
    "deu": [
        "Die Kinder sind heute zu Fuß zur Schule gegangen, weil der Bus nicht kam.",
        "Sie öffnete das Fenster und hörte dem Regen auf dem Dach zu.",
        "Mein Großvater hat diese Apfelbäume gepflanzt, bevor ich geboren wurde.",
        "Wenn das Wetter morgen gut ist, gehen wir am See angeln.",
    ],
    "tur": [
        "Otobüs gelmediği için çocuklar bu sabah okula birlikte yürüdüler.",
        "Pencereyi açtı ve çatıya düşen yağmuru dinledi.",
        "Dedem bu elma ağaçlarını ben doğmadan önce dikmiş.",
        "Yarın hava güzel olursa gölde balık tutmaya gideceğiz.",
    ],
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", nargs="+", default=list(SENTENCES))
    ap.add_argument("--ref-docs", type=int, default=200)
    args = ap.parse_args(argv)
    table = load_model_table()
    ok = True
    rng = random.Random(0)
    for lang in args.langs:
        row = table[lang]
        scorer = GoldfishScorer(row["model_id"], revision=row.get("revision") or None)
        nat = SENTENCES[lang]
        shuf = []
        for s in nat:
            w = s.split()
            rng.shuffle(w)
            shuf.append(" ".join(w))
        a = summarize_scores(score_texts(scorer, nat))["bpb"]
        b = summarize_scores(score_texts(scorer, shuf))["bpb"]
        line = f"{lang} {row['model_id']}: natural {a:.3f} bpb, shuffled {b:.3f} bpb"
        if row.get("ref_config"):
            pool = stream_reference_pool(row["ref_config"], max_docs=args.ref_docs)
            ref = length_matched_sample([len(s.encode()) for s in nat], pool, 50)
            r = summarize_scores(score_texts(scorer, ref))["bpb"]
            line += f", FineWeb reference {r:.3f} bpb (n={len(ref)})"
        print(line)
        if not a < b:
            ok = False
            print(f"FAIL {lang}: shuffled text is not costlier", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
