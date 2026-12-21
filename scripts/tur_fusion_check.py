"""Check the Turkish fusionalize transform (prereg H2b) on gold UD Turkish trees, and the parser.

Reports, for the UD Turkish IMST and BOUN test sets (CC BY-NC-SA 4.0 / CC BY-SA 4.0; downloaded
into a cache, never committed):

- **identity fidelity**: share of sentences whose parse-and-render equals the treebank text;
- **rule coverage** on gold trees: in-scope nouns and finite verbs whose chain was fused;
- **rule precision proxy**: for fused verbs, agreement of the surface-derived tense/aspect/mood
  with the treebank's features (person and number agree by construction);
- **round trip**: fused words that :func:`defuse` does not restore (must be 0);
- **look-alikes**: unfused words that :func:`defuse` would wrongly expand (a text-level
  ambiguity rate; information is still preserved at word level);
- with ``--stanza``: **analyzer accuracy** of the pinned Stanza Turkish model on the same test
  sentences (gold tokens given), as UPOS and feature accuracy on in-scope words, and the share of
  tokens whose fused form is the same from the predicted and from the gold parse.

    python scripts/tur_fusion_check.py [--stanza] [--json out.json]
    python scripts/tur_fusion_check.py --rank-endings data/processed/bible/tur/train.txt

``--rank-endings`` regenerates src/scdg/counterfactual/_fusion_table.py (the frozen ending order).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scdg.counterfactual import fusion as F
from scdg.counterfactual.sentence import parse_feats, read_conllu, render

UD = {
    "imst": "https://raw.githubusercontent.com/UniversalDependencies/UD_Turkish-IMST/master/tr_imst-ud-{split}.conllu",
    "boun": "https://raw.githubusercontent.com/UniversalDependencies/UD_Turkish-BOUN/master/tr_boun-ud-{split}.conllu",
}
TAM_FEATS = {  # how UD Turkish (IMST, BOUN) annotates each surface tense/aspect/mood suffix
    "PAST": lambda f: f.get("Tense") in ("Past", "Pqp") and f.get("Evident") != "Nfh",
    "EVID": lambda f: f.get("Evident") == "Nfh" or f.get("Tense") == "Pqp" or f.get("Aspect") == "Perf",
    "PROG": lambda f: f.get("Aspect") in ("Prog", "Imp"),
    "PROG2": lambda f: f.get("Aspect") in ("Prog", "Imp"),
    "FUT": lambda f: f.get("Tense") == "Fut" or f.get("Aspect") == "Prosp",
    "AOR_A": lambda f: f.get("Aspect") == "Hab", "AOR_I": lambda f: f.get("Aspect") == "Hab",
    "AOR_R": lambda f: f.get("Aspect") == "Hab", "NEGAOR": lambda f: f.get("Aspect") == "Hab",
    "NEC": lambda f: "Nec" in f.get("Mood", ""),
    "COND": lambda f: "Cnd" in f.get("Mood", "") or "Des" in f.get("Mood", ""),
    "OPT": lambda f: "Opt" in f.get("Mood", ""),
    "IMP": lambda f: "Imp" in f.get("Mood", ""),
}


def fetch(tb: str, split: str, cache: Path) -> Path:
    url = UD[tb].format(split=split)
    path = cache / url.rsplit("/", 1)[1]
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, path)
    return path


def _merged_feats(sent, i):
    w = sent.words[i]
    feats = dict(w.feats)
    j = F._clitic_aux(sent, i)
    if j is not None:
        feats.pop("VerbForm", None)
        for k, v in sent.words[j].feats.items():
            feats.setdefault(k, v)
            if k in ("Person", "Number", "Tense", "Evident", "Mood"):
                feats[k] = v
    return feats


def gold_report(sents) -> dict:
    ident = sum(render(s) == s.meta.get("text", render(s)) for s in sents)
    tam_ok = tam_n = 0
    looks = unfused = 0
    examples = []
    for s in sents:
        out = F.fusionalize(s)
        if len(examples) < 12 and 5 <= len(s) <= 12 and render(out) != render(s):
            examples.append([render(s), render(out)])
        for i, w in enumerate(s.words):
            if w.upos != "VERB":
                continue
            feats = _merged_feats(s, i)
            if not F._verb_in_scope(feats):
                continue
            form = w.form + (s.words[i + 1].form if F._clitic_aux(s, i) is not None else "")
            res = F.analyze_verb(form, feats, w.lemma)
            if res:
                tam_n += 1
                tam_ok += TAM_FEATS[res[1].cells[0]](feats)
        changed = {w.orig_id for w in out.words if w.form != s.word(w.orig_id).form}
        for w in s.words:
            if w.orig_id in changed or not w.form.isalpha():
                continue
            unfused += 1
            looks += F.defuse(w.form) != w.form
    d = F.corpus_report(sents)
    d.update({
        "sentences": len(sents), "identity_render_equals_text": round(ident / len(sents), 4),
        "verb_tam_agrees_with_gold": round(tam_ok / tam_n, 4) if tam_n else None,
        "unfused_words": unfused, "unfused_lookalikes": looks,
        "lookalike_rate": round(looks / unfused, 5) if unfused else None,
        "examples": examples,
    })
    return d


def ud_tokens(path: Path) -> list[list[tuple[str, int]]]:
    """Per sentence: (surface token, number of syntactic words) in CoNLL-U order."""
    out, cur, skip = [], [], 0
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.strip():
            if cur:
                out.append(cur)
            cur, skip = [], 0
            continue
        if line.startswith("#"):
            continue
        cols = line.split("\t")
        if "." in cols[0]:
            continue
        if "-" in cols[0]:
            a, b = (int(x) for x in cols[0].split("-"))
            cur.append((cols[1], b - a + 1))
            skip = b - a + 1
        elif skip:
            skip -= 1
        else:
            cur.append((cols[1], 1))
    if cur:
        out.append(cur)
    return out


def _token_forms(sent, gold_tokens=None, stanza_sent=None) -> list[str]:
    """Concatenated (possibly fused) word forms per surface token, in token order.

    Word ``orig_id`` values survive the transform, so each output word is mapped back to the
    token that held its source word; a clitic merged into the verb leaves its token's other
    part empty, which is fine because both sides are built the same way.
    """
    sizes = [n for _, n in gold_tokens] if gold_tokens is not None else [len(t.words) for t in stanza_sent.tokens]
    owner, k = {}, 1
    for t, n in enumerate(sizes):
        for _ in range(n):
            owner[k] = t
            k += 1
    out = [""] * len(sizes)
    for w in sent.words:
        out[owner[w.orig_id]] += w.form
    return out


def stanza_report(sents, path: Path, tb: str) -> dict:
    """Parse the gold tokens with the pinned Stanza Turkish pipeline and compare with the gold trees."""
    import stanza

    from scdg.counterfactual.parse import (
        PROCESSORS,
        make_pipeline,
        stanza_sentence_to_sentence,
    )

    nlp = make_pipeline("tur", tokenize_pretokenized=True)
    toks = ud_tokens(path)
    assert len(toks) == len(sents), "token reader and sentence reader disagree"
    doc = nlp([[t for t, _ in ts] for ts in toks])
    keys = ("Case", "Number", "Person", "Number[psor]", "Person[psor]")
    n = upos_ok = feat_ok = mwt_ok = 0
    tok_n = tok_same = fused_n = fused_same = 0
    for gold, ps, gt in zip(sents, doc.sentences, toks):
        pred = stanza_sentence_to_sentence(ps, {})
        gi = 0
        for (form, nw), ptok in zip(gt, ps.tokens):
            gws = gold.words[gi:gi + nw]
            gi += nw
            mwt_ok += len(ptok.words) == nw
            if len(ptok.words) != nw:
                continue
            for gw, pw in zip(gws, ptok.words):
                if gw.upos not in ("NOUN", "PROPN", "VERB"):
                    continue
                n += 1
                upos_ok += pw.upos == gw.upos
                pf = parse_feats(pw.feats or "")
                feat_ok += all(pf.get(k) == gw.feats.get(k) for k in keys)
        # fused form of each surface token, from the gold and from the predicted parse
        ga, pa = _token_forms(F.fusionalize(gold), gt), _token_forms(F.fusionalize(pred), None, ps)
        for (form, _), x, y in zip(gt, ga, pa):
            tok_n += 1
            tok_same += x == y
            if x != form or y != form:
                fused_n += 1
                fused_same += x == y
    n_tok = sum(len(t) for t in toks)
    return {
        "treebank": tb, "stanza": stanza.__version__, "processors": PROCESSORS["tr"],
        "tokens": n_tok, "mwt_split_agrees": round(mwt_ok / n_tok, 4),
        "inscope_words_compared": n,
        "upos_accuracy_noun_propn_verb": round(upos_ok / n, 4) if n else None,
        "case_number_person_psor_all_correct": round(feat_ok / n, 4) if n else None,
        "output_tokens_identical": round(tok_same / tok_n, 4) if tok_n else None,
        "fused_tokens_compared": fused_n,
        "fused_tokens_identical": round(fused_same / fused_n, 4) if fused_n else None,
    }


def rank_endings(texts: list[Path], cache: Path) -> None:
    """Order all CVC endings by how rarely their realizations end a word; write the frozen table."""
    finals: Counter = Counter()
    word_re = re.compile(r"[^\W\d_]+", re.UNICODE)
    for tb in UD:
        for split in ("train", "dev", "test"):
            for s in read_conllu(fetch(tb, split, cache)):
                for w in s.words:
                    lw = F.tr_lower(w.form)
                    if len(lw) >= 4:
                        finals[lw[-3:]] += 1
    for t in texts:
        for lw in word_re.findall(F.tr_lower(t.read_text(encoding="utf-8"))):
            if len(lw) >= 4:
                finals[lw[-3:]] += 1
    cands = F._all_endings()
    score = {c: sum(finals[r] for r in F._realizations(c)) for c in cands}
    order = sorted(cands, key=lambda c: (score[c], c))
    out = Path(__file__).resolve().parents[1] / "src/scdg/counterfactual/_fusion_table.py"
    lines = ['"""Frozen order of the invented CVC endings for the Turkish fusionalize transform (H2b).',
             "",
             "Generated once by ``scripts/tur_fusion_check.py --rank-endings`` (rarest word-final",
             "trigram first over the UD Turkish IMST + BOUN treebanks and the Turkish Bible). Do not",
             'regenerate without a recorded deviation: the table is part of the pre-registered transform."""',
             "", "ENDING_ORDER = ["]
    for k in range(0, len(order), 12):
        lines.append("    " + ", ".join(f'"{c}"' for c in order[k:k + 12]) + ",")
    lines.append("]")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    used = len(F.NOUN_BUNDLES) + len(F.VERB_BUNDLES)
    print(f"wrote {out}; {used} of {len(order)} endings used; worst used score {score[order[used - 1]]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=Path("data/raw/ud"))
    ap.add_argument("--split", default="test")
    ap.add_argument("--stanza", action="store_true", help="also measure the pinned Stanza parser")
    ap.add_argument("--json", type=Path)
    ap.add_argument("--rank-endings", nargs="*", type=Path, metavar="TEXT")
    args = ap.parse_args()
    if args.rank_endings is not None:
        rank_endings(args.rank_endings, args.cache)
        return 0
    report = {}
    for tb in UD:
        path = fetch(tb, args.split, args.cache)
        sents = list(read_conllu(path))
        report[tb] = {"gold": gold_report(sents)}
        if args.stanza:
            report[tb]["stanza"] = stanza_report(sents, path, tb)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
