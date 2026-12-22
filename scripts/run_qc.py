"""Quality check of every finished run under results/: what would need a rerun, and what to watch.

    python scripts/run_qc.py [--repo .] [--out build/run_qc.md]

Complements scripts/independent_check.py (which recomputes bits and gates) with run-health checks:

* hard problems (the run should be rerun or excluded): missing files, a curve that stops before
  ``total_steps`` (truncated training), non-finite or non-positive bits, ``verse_bits.tsv`` that disagrees with
  the final curve record, held-out verse count or order that differs from the Bible reference, a Bible-arm recipe
  that differs from the frozen ``configs/bible.yaml`` (byte runs use ``byte_block_size``; bible-llama has its own
  model block), truncated verses, an eval split other than test, a non-grouped train step, a trainer commit before
  the ``prereg-v1`` tag, and data that differ among seeds/tokenizers of one language (bytes, verses, tokens,
  ``data_sha256``);
* warnings (no rerun, but worth knowing): final test bits more than 2% above the curve minimum (overfitting
  late), a jump of more than 5% between consecutive evaluations (instability), seed spread above 2% of total
  bits, runs still improving more than 0.5% over the last 5% of training, and test verses whose byte length
  departs strongly from the English verse (versification boundary shifts in the source translation).

Exit status 1 when any hard problem is found.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import math
import os
import statistics as st
import subprocess
import sys

import yaml

GROUPED = "length-grouped"


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    repo = a.repo
    out = a.out or os.path.join(repo, "build", "run_qc.md")
    frozen = yaml.safe_load(open(os.path.join(repo, "configs", "bible.yaml")))
    tag = git(repo, "rev-parse", "prereg-v1^{commit}").stdout.strip()
    anc: dict[str, bool | None] = {}

    def after_tag(sha):
        if not sha or not tag:
            return None
        if sha not in anc:
            if git(repo, "cat-file", "-e", f"{sha}^{{commit}}").returncode:
                git(repo, "fetch", "-q", "--no-tags", "origin", sha)
            r = git(repo, "merge-base", "--is-ancestor", tag, sha).returncode
            anc[sha] = {0: True, 1: False}.get(r)
        return anc[sha]

    hard = collections.defaultdict(list)
    warn = collections.defaultdict(list)
    runs = []
    ref_ids = None
    for m in sorted(glob.glob(os.path.join(repo, "results", "*", "*", "*", "seed*", "meta.json"))):
        d = os.path.dirname(m)
        arm, lang, tok, seed = os.path.relpath(d, os.path.join(repo, "results")).split(os.sep)
        if arm == "sweep" or arm.endswith(("-pilot", "-dev")):
            continue
        key = f"{arm}/{lang}/{tok}/{seed}"
        meta = json.load(open(m))
        neural = "config" in meta
        bible = arm.startswith("bible")
        H = hard[key].append
        W = warn[key].append
        for f in ("curve.jsonl", "verse_bits.tsv"):
            if not os.path.exists(os.path.join(d, f)):
                H(f"missing {f}")
        if neural:
            c = meta["config"]
            ok = after_tag(meta.get("git_sha"))
            if ok is False:
                H("trained before prereg-v1")
            elif ok is None:
                H(f"git_sha {meta.get('git_sha')} not found")
            if meta.get("eval_split") != "test":
                H(f"eval_split {meta.get('eval_split')}")
            if meta.get("train_step") != GROUPED:
                H(f"train_step {meta.get('train_step')}")
            if meta.get("untagged_test_override"):
                H("untagged_test_override")
            if bible:
                for sec in ("model", "train"):
                    if sec == "model" and arm == "bible-llama":
                        continue
                    for k, v in frozen[sec].items():
                        got = c[sec].get(k)
                        if sec == "model" and k == "block_size" and tok == "byte":
                            v = frozen["model"]["byte_block_size"]
                        if got != v:
                            H(f"{sec}.{k}={got}, frozen {v}")
                if c.get("tokenizer", {}).get("vocab_size") != frozen["tokenizer"]["vocab_size"]:
                    H(f"tokenizer.vocab_size={c.get('tokenizer', {}).get('vocab_size')}")
                for k in ("truncated_train", "truncated_test", "truncated_dev"):
                    if meta.get(k):
                        H(f"{k}={meta[k]}")
            want = meta.get("steps_per_epoch", 0) * c["train"]["epochs"]
            if meta.get("total_steps") != want:
                H(f"total_steps {meta.get('total_steps')} != steps_per_epoch x epochs {want}")
        recs = []
        if os.path.exists(os.path.join(d, "curve.jsonl")):
            recs = [json.loads(x) for x in open(os.path.join(d, "curve.jsonl")) if x.strip()]
        vb = []
        if os.path.exists(os.path.join(d, "verse_bits.tsv")):
            vb = [x.split("\t") for x in open(os.path.join(d, "verse_bits.tsv")).read().splitlines()[1:] if x]
        ids = [x[0] for x in vb]
        bits = [float(x[1]) for x in vb]
        if bible:
            if meta.get("test_verses") != len(vb):
                H(f"verse_bits rows {len(vb)} != test_verses {meta.get('test_verses')}")
            if ref_ids is None and arm == "bible" and ids:
                ref_ids = ids
            if ref_ids and ids != ref_ids:
                H("held-out verse ids/order differ from the Bible reference")
        if any(not math.isfinite(v) or v <= 0 for v in bits):
            H("non-finite or non-positive verse bits")
        tb = [r["test_bits_total"] for r in recs]
        if recs:
            if recs[-1]["step"] != meta.get("total_steps"):
                H(f"curve ends at step {recs[-1]['step']} of {meta.get('total_steps')} (truncated training)")
            if any(not math.isfinite(x) for x in tb):
                H("non-finite test bits in curve")
            if bits and abs(sum(bits) - tb[-1]) > 1e-3 * tb[-1]:
                H(f"verse_bits sum {sum(bits):.0f} != final curve {tb[-1]:.0f}")
            if neural and len(tb) > 3:
                if len(recs) < 21:
                    H(f"only {len(recs)} curve evaluations (expected 21)")
                lo = min(tb[1:])
                if tb[-1] > 1.02 * lo:
                    W(f"final test bits {tb[-1] / lo - 1:+.1%} above the curve minimum (late overfitting)")
                jump = max(tb[i] / tb[i - 1] - 1 for i in range(2, len(tb)))
                if jump > 0.05:
                    W(f"test bits jump {jump:+.1%} between evaluations")
                if tb[-2] / tb[-1] - 1 > 0.005:
                    W(f"still improving {tb[-2] / tb[-1] - 1:.1%} over the last 5% of training")
                tl = [r.get("train_loss") for r in recs[1:] if r.get("train_loss") is not None]
                if any(not math.isfinite(x) for x in tl):
                    H("non-finite train_loss")
        runs.append(dict(key=key, arm=arm, lang=lang, tok=tok, neural=neural, bits=sum(bits) if bits else None,
                         data=json.dumps([meta.get(k) for k in ("train_verses", "test_verses", "test_bytes")]),
                         tokdata=json.dumps([meta.get(k) for k in ("train_bytes", "train_tokens", "test_tokens",
                                                                   "params", "vocab_size")]),
                         sha=json.dumps(meta.get("data_sha256"), sort_keys=True) if meta.get("data_sha256") else None,
                         bytes={x[0]: int(x[3]) for x in vb} if vb and len(vb[0]) > 3 else None))

    # consistency within a language
    by = collections.defaultdict(list)
    for r in runs:
        by[(r["arm"], r["lang"])].append(r)
    group_warn = []
    for (arm, lang), rs in sorted(by.items()):
        neur = [r for r in rs if r["neural"]]
        for field in ("data", "sha"):
            vals = {r[field] for r in neur if r[field]}
            if len(vals) > 1:
                for r in neur:
                    hard[r["key"]].append(f"{field} differs from other runs of {arm}/{lang}")
        for tok in ("bpe", "byte"):
            rt = [r for r in neur if r["tok"] == tok]
            if len({r["tokdata"] for r in rt}) > 1:
                for r in rt:
                    hard[r["key"]].append(f"tokenized data differ among seeds of {arm}/{lang}/{tok}")
            b = [r["bits"] for r in rt if r["bits"]]
            if len(b) >= 2:
                spread = (max(b) - min(b)) / st.mean(b)
                if spread > 0.02:
                    group_warn.append(f"`{arm}/{lang}/{tok}`: seed spread {spread:.1%} of total bits "
                                      f"({math.log2(max(b) / min(b)):.3f} log2) over {len(b)} seeds")

    # versification: test verses whose byte length departs strongly from English, in adjacent pairs
    ref = {r["lang"]: r["bytes"] for r in runs if r["arm"] == "bible" and r["tok"] == "bpe" and r["bytes"]}
    shifts = []
    if "eng" in ref and ref_ids:
        eng = ref["eng"]
        for lang, b in sorted(ref.items()):
            scale = sum(b.values()) / sum(eng.values())
            ratio = [b[v] / eng[v] / scale for v in ref_ids]
            for i in range(len(ref_ids) - 1):
                lo, hi = sorted((ratio[i], ratio[i + 1]))
                if lo < 0.5 and hi > 2.0:
                    shifts.append(f"`{lang}` {ref_ids[i]} / {ref_ids[i + 1]} (x{ratio[i]:.2f} / x{ratio[i + 1]:.2f})")

    n_hard = sum(1 for v in hard.values() if v)
    lines = ["# Run quality check", "",
             f"{len(runs)} finished runs checked ({sum(r['neural'] for r in runs)} neural, "
             f"{sum(not r['neural'] for r in runs)} n-gram); prereg-v1 = `{tag[:7]}`.", "",
             f"## Hard problems (rerun or exclude): {n_hard} runs", ""]
    lines += [f"- `{k}`: {'; '.join(v)}" for k, v in sorted(hard.items()) if v] or ["None."]
    lines += ["", "## Warnings (no rerun needed)", ""]
    lines += [f"- `{k}`: {'; '.join(v)}" for k, v in sorted(warn.items()) if v]
    lines += [f"- {w}" for w in group_warn]
    lines += ["", "## Possible versification shifts (adjacent test verses, bytes vs English)", ""]
    lines += [f"- {s}" for s in shifts] or ["None."]
    lines += ["", "Totals per language are unaffected (both verses are held out); per-verse analyses (H4) see "
              "the boundary moved."]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w").write("\n".join(lines) + "\n")
    print(f"{len(runs)} runs, {n_hard} with hard problems -> {out}")
    return 1 if n_hard else 0


if __name__ == "__main__":
    sys.exit(main())
