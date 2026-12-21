"""How much do parser errors change the counterfactual corpora? (reviewer item: coverage and parser accuracy)

Takes gold Universal Dependencies trees, re-parses the same tokens with the pinned Stanza pipeline (gold
tokenization, so the comparison is word-aligned), and reports:

* parser accuracy: UPOS, UAS and LAS over all words (punctuation included, the CoNLL 2018 convention);
* per variant, *coverage* (share of sentences the variant changes) on gold trees and on predicted trees;
* per variant, *agreement*: share of sentences whose rendered output from the predicted parse is exactly the
  output from the gold parse. ``1 - agreement`` is the share of sentences that the parser pushes off the
  intended counterfactual. Agreement among sentences the gold variant changes is reported separately, since
  unchanged sentences agree trivially.

Gold tokenization makes this an upper bound on pipeline quality; the Bible and UN corpora are tokenized by
Stanza itself. Runs on a GitHub runner or the Mac Mini (Stanza models download from Hugging Face):

    python -m scdg.counterfactual.parser_check --out build/cf_parser_check [--limit 0]
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from .morph import GenderRemover
from .registry import TEXT_TRANSFORMS, TRANSFORMS, Variant, variants_for
from .sentence import Sentence, read_conllu, render, write_conllu

UD_DEV = {
    "eng": "https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/r2.15/en_ewt-ud-dev.conllu",
    "hin": "https://raw.githubusercontent.com/UniversalDependencies/UD_Hindi-HDTB/r2.15/hi_hdtb-ud-dev.conllu",
}


# ----- pure parts (unit-tested without Stanza) -----------------------------------------------------------
def with_predicted(gold: Sentence, pred: Sequence[dict]) -> Sentence:
    """Copy ``gold`` (forms, spacing, casing) with the parser's lemma/upos/xpos/feats/head/deprel."""
    if len(pred) != len(gold.words):
        raise ValueError(f"parser returned {len(pred)} words for {len(gold.words)} gold words")
    out = gold.copy()
    for w, p in zip(out.words, pred):
        w.lemma, w.upos, w.xpos = p.get("lemma") or "_", p.get("upos") or "_", p.get("xpos") or "_"
        w.feats, w.head, w.deprel = dict(p.get("feats") or {}), int(p.get("head") or 0), p.get("deprel") or "dep"
    return out


def attachment_scores(gold: Iterable[Sentence], pred: Iterable[Sentence]) -> dict[str, float]:
    n = upos = uas = las = 0
    for g, p in zip(gold, pred):
        for gw, pw in zip(g.words, p.words):
            n += 1
            upos += gw.upos == pw.upos
            if gw.head == pw.head:
                uas += 1
                las += gw.base_rel == pw.base_rel  # labels compared without subtypes, as in CoNLL 2018 LAS
    return {"words": n, "upos": upos / n, "uas": uas / n, "las": las / n} if n else {"words": 0}


def variant_outputs(sents: Sequence[Sentence], v: Variant, fns: dict[str, Callable]) -> list[str]:
    outs = []
    for s in sents:
        for name in v.tree:
            s = fns[name](s)
        text = render(s)
        for name in v.text:
            text = TEXT_TRANSFORMS[name](text)
        outs.append(text)
    return outs


def compare_variants(lang: str, gold: Sequence[Sentence], pred: Sequence[Sentence]) -> list[dict]:
    """Coverage on gold and predicted trees and gold-vs-predicted output agreement, per variant of ``lang``."""
    fns_gold = dict(TRANSFORMS, gender_remove=GenderRemover().fit(gold))
    fns_pred = dict(TRANSFORMS, gender_remove=GenderRemover().fit(pred))
    base = [render(s) for s in gold]
    rows = []
    for v in variants_for(lang):
        og = variant_outputs(gold, v, fns_gold)
        op = variant_outputs(pred, v, fns_pred)
        n = len(gold)
        changed = [i for i in range(n) if og[i] != base[i]]
        agree = [og[i] == op[i] for i in range(n)]
        rows.append({
            "lang": lang, "variant": v.name, "sentences": n,
            "coverage_gold": len(changed) / n,
            "coverage_pred": sum(op[i] != base[i] for i in range(n)) / n,
            "agreement": sum(agree) / n,
            "agreement_changed": (sum(agree[i] for i in changed) / len(changed)) if changed else None,
        })
    return rows


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def markdown_report(scores: dict[str, dict], rows: list[dict], meta: dict) -> str:
    lines = ["# Counterfactual transforms: parser accuracy and gold-vs-parsed agreement", "",
             f"Stanza {meta.get('stanza', '?')}, gold tokenization, UD dev sets ({', '.join(meta.get('ud', []))}).",
             "", "| language | words | UPOS | UAS | LAS |", "| --- | --- | --- | --- | --- |"]
    for lang, s in scores.items():
        lines.append(f"| {lang} | {s['words']} | {_pct(s['upos'])} | {_pct(s['uas'])} | {_pct(s['las'])} |")
    lines += ["", ("Coverage = share of sentences the variant changes. Agreement = share whose output from the "
                   "predicted parse equals the output from the gold parse; 'agreement (changed)' is restricted to "
                   "sentences the gold variant changes."), "",
              "| language | variant | coverage (gold) | coverage (parsed) | agreement | agreement (changed) |",
              "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['lang']} | {r['variant']} | {_pct(r['coverage_gold'])} | {_pct(r['coverage_pred'])} "
                     f"| {_pct(r['agreement'])} | {_pct(r['agreement_changed'])} |")
    return "\n".join(lines) + "\n"


# ----- Stanza side ----------------------------------------------------------------------------------------
def stanza_parse_pretokenized(lang: str, sents: Sequence[Sentence], batch: int = 256) -> list[Sentence]:
    import stanza

    from .parse import STANZA_LANG, check_torch

    check_torch()
    code = STANZA_LANG.get(lang, lang)
    procs = "tokenize,pos,lemma,depparse"
    stanza.download(code, processors=procs, verbose=False)
    nlp = stanza.Pipeline(code, processors=procs, tokenize_pretokenized=True, verbose=False, download_method=None)
    out: list[Sentence] = []
    for b in range(0, len(sents), batch):
        chunk = sents[b:b + batch]
        doc = nlp([[w.form for w in s.words] for s in chunk])
        if len(doc.sentences) != len(chunk):
            raise RuntimeError(f"Stanza returned {len(doc.sentences)} sentences for {len(chunk)}")
        for g, ss in zip(chunk, doc.sentences):
            pred = [{"lemma": w.lemma, "upos": w.upos, "xpos": w.xpos, "head": w.head, "deprel": w.deprel,
                     "feats": dict(kv.split("=", 1) for kv in (w.feats or "").split("|") if "=" in kv)}
                    for w in ss.words]
            out.append(with_predicted(g, pred))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("build/cf_parser_check"))
    ap.add_argument("--cache", type=Path, default=Path("data/raw/ud"))
    ap.add_argument("--langs", nargs="+", default=list(UD_DEV))
    ap.add_argument("--limit", type=int, default=0, help="first N sentences per language (0 = all)")
    args = ap.parse_args(argv)
    import stanza

    args.out.mkdir(parents=True, exist_ok=True)
    args.cache.mkdir(parents=True, exist_ok=True)
    scores, rows = {}, []
    for lang in args.langs:
        url = UD_DEV[lang]
        path = args.cache / url.rsplit("/", 1)[1]
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        gold = list(read_conllu(path))
        if args.limit:
            gold = gold[: args.limit]
        pred = stanza_parse_pretokenized(lang, gold)
        write_conllu(pred, args.out / f"{lang}.pred.conllu")
        scores[lang] = attachment_scores(gold, pred)
        rows += compare_variants(lang, gold, pred)
        print(lang, scores[lang], flush=True)
    meta = {"stanza": stanza.__version__, "ud": [UD_DEV[lg].rsplit("/", 1)[1] for lg in args.langs],
            "tokenization": "gold"}
    (args.out / "parser_check.json").write_text(json.dumps({"meta": meta, "scores": scores, "variants": rows},
                                                           indent=2) + "\n")
    report = markdown_report(scores, rows, meta)
    (args.out / "report.md").write_text(report)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
