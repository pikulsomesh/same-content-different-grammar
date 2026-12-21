"""Independent cross-check of the analysis pipeline's per-run bits, rankings and gate G1 (no scdg imports).

    python scripts/independent_check.py [REPO] [OUT]      # defaults: . and build/independent_check

Written separately from src/scdg/analysis/ (not reading it) to catch implementation errors there. It reads
results/<arm>/<lang>/<tokenizer>/seed<k>/{meta.json,curve.jsonl,verse_bits.tsv} and writes runs.csv,
rankings.csv and gates.json: per-run mean log2 bits per verse, seed-mean rankings (rank 1 = fewest bits),
G1a seed-pair Spearman rho by seed number (not slot), G1b, and neural vs n-gram rho. It also lists data issues:
verse_bits.tsv vs the final curve record, test_bits_total vs the sum of verse bits, verse-id order across runs
of the Bible arms, eval split, failed runs (prereg section 8) and runs trained before the prereg-v1 tag.
"""
import json, math, os, subprocess, sys, csv, itertools, collections
import numpy as np
REPO = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "build", "independent_check")
TAG = subprocess.run(["git", "-C", REPO, "rev-parse", "prereg-v1^{commit}"], capture_output=True, text=True).stdout.strip()
os.makedirs(OUT, exist_ok=True)

def is_desc(sha):
    if not sha: return False
    r = subprocess.run(["git","-C",REPO,"merge-base","--is-ancestor",TAG,sha],capture_output=True)
    return r.returncode == 0

def avg_ranks(x):
    x = np.asarray(x, float); order = np.argsort(x, kind="mergesort"); r = np.empty(len(x))
    i = 0; xs = x[order]
    while i < len(x):
        j = i
        while j+1 < len(x) and xs[j+1] == xs[i]: j += 1
        r[order[i:j+1]] = (i+j)/2 + 1; i = j+1
    return r
def spearman(a, b):
    ra, rb = avg_ranks(a), avg_ranks(b)
    ra -= ra.mean(); rb -= rb.mean()
    return float((ra*rb).sum()/math.sqrt((ra**2).sum()*(rb**2).sum()))

runs = []; issues = []; ref_ids = None
for arm in sorted(os.listdir(f"{REPO}/results")):
    ad = f"{REPO}/results/{arm}"
    if not os.path.isdir(ad) or arm in ("sweep","counterfactual","naturalness"): continue
    for lang in sorted(os.listdir(ad)):
        for tok in sorted(os.listdir(f"{ad}/{lang}")):
            for sd in sorted(os.listdir(f"{ad}/{lang}/{tok}")):
                d = f"{ad}/{lang}/{tok}/{sd}"
                if not os.path.exists(f"{d}/verse_bits.tsv"): issues.append(f"{d}: no verse_bits.tsv"); continue
                meta = json.load(open(f"{d}/meta.json"))
                rows = list(csv.DictReader(open(f"{d}/verse_bits.tsv"), delimiter="\t"))
                ids = [r["verse_id"] for r in rows]; bits = np.array([float(r["bits"]) for r in rows])
                curve = [json.loads(l) for l in open(f"{d}/curve.jsonl")] if os.path.exists(f"{d}/curve.jsonl") else []
                key = (arm, lang, tok, int(sd[4:]))
                # consistency checks
                if not np.all(np.isfinite(bits)) or np.any(bits <= 0): issues.append(f"{d}: non-finite/non-positive bits")
                if len(set(ids)) != len(ids): issues.append(f"{d}: duplicate verse ids")
                if curve:
                    last = curve[-1]
                    if "verse_bits" in last:
                        cb = np.array(last["verse_bits"], float)
                        if len(cb) != len(bits): issues.append(f"{d}: curve final has {len(cb)} verses vs tsv {len(bits)}")
                        else:
                            m = np.max(np.abs(cb-bits)/bits)
                            if m > 1e-3: issues.append(f"{d}: tsv vs final curve verse_bits max rel diff {m:.2e}")
                    tb = last.get("test_bits_total")
                    if tb is not None and abs(tb-bits.sum())/tb > 1e-4: issues.append(f"{d}: test_bits_total {tb:.1f} != sum tsv {bits.sum():.1f}")
                    if last.get("step") != meta.get("total_steps"): issues.append(f"{d}: last curve step {last.get('step')} != total_steps {meta.get('total_steps')}")
                    losses = [c.get("train_loss") for c in curve if c.get("train_loss") is not None]
                    failed = (not all(math.isfinite(x) for x in losses)) or (curve[-1]["test_bits_total"] > curve[0]["test_bits_total"])
                else:
                    failed = False
                if meta.get("eval_split","test") != "test": issues.append(f"{d}: eval_split {meta.get('eval_split')}")
                if meta.get("test_verses") not in (None, len(bits)): issues.append(f"{d}: meta test_verses {meta.get('test_verses')} vs {len(bits)}")
                if ref_ids is None and arm=="bible": ref_ids = ids
                eligible = (is_desc(meta.get("git_sha")) and not meta.get("untagged_test_override")) if TAG else None
                runs.append(dict(arm=arm, lang=lang, tok=tok, seed=key[3], ids=ids, bits=bits, failed=failed,
                                 eligible=eligible, sha=meta.get("git_sha"), ncurve=len(curve), meta=meta,
                                 mean_log2=float(np.mean(np.log2(bits))), bpv=float(bits.mean()), total=float(bits.sum())))
# verse alignment across all runs
for r in runs:
    if r["arm"].startswith("bible") and r["ids"] != ref_ids: issues.append(f"{r['arm']}/{r['lang']}/{r['tok']}/seed{r['seed']}: verse ids differ from bible reference ({len(r['ids'])} vs {len(ref_ids)})")

with open(f"{OUT}/runs.csv","w") as f:
    w = csv.writer(f); w.writerow(["arm","lang","tok","seed","n","mean_log2_bits","bits_per_verse","total_bits","failed","eligible","git_sha","ncurve"])
    for r in runs: w.writerow([r["arm"],r["lang"],r["tok"],r["seed"],len(r["bits"]),r["mean_log2"],r["bpv"],r["total"],r["failed"],r["eligible"],r["sha"],r["ncurve"]])

# rankings: seed-mean of per-run mean log2 bits; rank 1 = fewest bits
groups = collections.defaultdict(dict)
for r in runs:
    if r["eligible"] is False or r["failed"]: continue
    groups[(r["arm"], r["tok"])].setdefault(r["lang"], {})[r["seed"]] = r["mean_log2"]
rank_rows = []
for (arm,tok), langs in sorted(groups.items()):
    items = sorted(((float(np.mean(list(s.values()))), l, len(s)) for l, s in langs.items()))
    rk = avg_ranks([m for m,_,_ in items])
    for (m,l,n), k in zip(items, rk): rank_rows.append((arm,tok,l,m,k,n))
with open(f"{OUT}/rankings.csv","w") as f:
    w = csv.writer(f); w.writerow(["arm","tok","lang","mean_log2_bits","rank","n_seeds"]); w.writerows(rank_rows)

# G1a / G1b on arm bible, 50-language selection (exclude cf variants / extras)
sel = [row["lang"] for row in csv.DictReader(open(f"{REPO}/data/bible/selection.csv"))]
res = {"selection_n": len(sel)}
for tok in ("bpe","byte"):
    L = {l: s for l, s in groups.get(("bible",tok),{}).items() if l in sel}
    pairs = {}
    for a, b in itertools.combinations(range(3), 2):
        common = [l for l in L if a in L[l] and b in L[l]]
        if len(common) >= 3:
            pairs[f"{a}-{b}"] = dict(n=len(common), rho=spearman([L[l][a] for l in common],[L[l][b] for l in common]))
    res[f"G1a_{tok}"] = dict(n_langs_any=len(L), n_langs_3seeds=sum(len(s)==3 for s in L.values()), pairs=pairs)
A = {l: np.mean(list(s.values())) for l, s in groups.get(("bible","bpe"),{}).items() if l in sel}
B = {l: np.mean(list(s.values())) for l, s in groups.get(("bible","byte"),{}).items() if l in sel}
common = sorted(set(A)&set(B))
if len(common) >= 3: res["G1b"] = dict(n=len(common), langs=common, rho=spearman([A[l] for l in common],[B[l] for l in common]))
# neural vs ngram
for ng in ("bible-ngram","bible-ngram-char"):
    N = {l: np.mean(list(s.values())) for l, s in groups.get((ng,"byte"),{}).items()}
    for tok, D in (("bpe",A),("byte",B)):
        c = sorted(set(D)&set(N))
        if len(c) >= 3: res[f"rho_{tok}_vs_{ng}"] = dict(n=len(c), rho=spearman([D[l] for l in c],[N[l] for l in c]))
res["n_runs"] = len(runs); res["n_failed"] = [f"{r['arm']}/{r['lang']}/{r['tok']}/{r['seed']}" for r in runs if r["failed"]]
res["n_ineligible"] = [f"{r['arm']}/{r['lang']}/{r['tok']}/{r['seed']}" for r in runs if r["eligible"] is False]
res["issues"] = issues
json.dump(res, open(f"{OUT}/gates.json","w"), indent=1, default=str)
print(json.dumps({k:v for k,v in res.items() if k!="issues"}, indent=1, default=str)); print("ISSUES", len(issues)); print("\n".join(issues[:40]))
