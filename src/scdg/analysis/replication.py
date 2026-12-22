"""Bible arm vs synthetic arm: the prereg section 2 agreement rule for H1-H4.

    python -m scdg.analysis replicate --primary build/analysis --replication build/analysis-synth

Section 2 (registered with the synthetic arm as a confirmatory replication): "If the synthetic arm runs, its H1-H4
results are reported beside the Bible results, and a hypothesis counts as supported only if both arms agree in
direction; disagreement is reported as such."

Each input is a directory written by :func:`scdg.analysis.pipeline.run` (``summary.json`` with the registered R
models). This module reads the two verdicts per hypothesis and applies the rule; it fits nothing itself, so the tests,
thresholds and SESOI are exactly the ones each arm's build used.

Operational reading of "agree in direction" (DEVIATIONS 2026-12-22):

* a hypothesis is **supported** only when both arms return ``supported``;
* it is **refuted** when both arms return ``refuted`` with estimates of the same sign (for H3, both refuted);
* when one arm is ``supported`` or ``refuted`` and the other is not the same, the arms **disagree** and the
  hypothesis is not supported; the table reports both verdicts;
* when both arms are ``inconclusive`` the hypothesis is **inconclusive**;
* when an arm has no result (synthetic runs not finished, R models skipped) the Bible verdict is reported as
  **provisional** with what is missing. H4 and H2b take their synthetic side from arm ``synth-cf``.

H1b is tested on the UN arm only (section 2: the UN scale counterfactual), so it is reported as outside the
replication rather than compared with itself.

Also reported (exploratory): Spearman's rho between the Bible and synthetic seed-averaged language rankings, per
tokenizer, over the languages both arms have.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HYPOTHESES = ("H1", "H2", "H3", "H2b", "H4")
OUTSIDE = {"H1b": "UN arm only (section 2: the UN scale counterfactual); not part of the synthetic replication"}
DECIDED = ("supported", "refuted")


def _load(d: Path | None) -> dict | None:
    if d is None:
        return None
    p = Path(d) / "summary.json"
    return json.loads(p.read_text()) if p.exists() else None


def _hyp(summary: dict | None, h: str) -> tuple[str | None, dict]:
    """(verdict, result dict) of one hypothesis, or (None, {"reason": ...}) when there is none."""
    if summary is None:
        return None, {"reason": "no build"}
    conf = summary.get("confirmatory") or {}
    if conf.get("status") != "ok":
        return None, {"reason": f"R models {conf.get('status', 'missing')}"
                                + (f" ({conf['reason']})" if conf.get("reason") else "")}
    r = conf.get(h) or {}
    v = r.get("verdict")
    if v in (None, "not run"):
        return None, {"reason": r.get("reason", "not run")}
    return v, r


def _estimate(r: dict) -> float | None:
    """Signed point estimate of the registered contrast (H1/H2/H2b: primary log2 coefficient)."""
    p = r.get("primary") if isinstance(r.get("primary"), dict) else None
    est = (p or {}).get("est")
    if isinstance(est, list):
        est = est[0] if est else None
    try:
        return float(est) if est is not None and np.isfinite(float(est)) else None
    except (TypeError, ValueError):
        return None


def combine(h: str, vb: str | None, rb: dict, vs: str | None, rs: dict) -> dict:
    eb, es = _estimate(rb), _estimate(rs)
    same_sign = None if eb is None or es is None else bool(np.sign(eb) == np.sign(es))
    row = dict(hypothesis=h, bible=vb or "no result", synthetic=vs or "no result", bible_est=eb, synthetic_est=es,
               same_sign=same_sign)
    if vb is None:
        row.update(status="no Bible result", note=rb.get("reason", ""))
    elif vs is None:
        row.update(status=f"provisional ({vb}, Bible arm only)", note=f"synthetic arm: {rs.get('reason', 'no result')}")
    elif vb == vs == "supported":
        row.update(status="supported (both arms)", note="")
    elif vb == vs == "refuted" and same_sign is not False:
        row.update(status="refuted (both arms)", note="")
    elif vb == vs == "refuted":
        row.update(status="arms disagree", note="both refuted, but the estimates have opposite signs")
    elif vb == vs:
        row.update(status=f"{vb} (both arms)", note="")
    elif vb in DECIDED or vs in DECIDED:
        row.update(status="arms disagree", note="not supported under the section 2 rule; both verdicts reported")
    else:
        row.update(status="inconclusive", note=f"Bible {vb}, synthetic {vs}")
    return row


def ranking_agreement(primary: Path, arm_a: str = "bible", arm_b: str = "synth") -> list[dict]:
    p = Path(primary) / "tables" / "rankings.csv"
    if not p.exists():
        return []
    r = pd.read_csv(p, dtype={"lang": str})
    out = []
    for tok in sorted(r["tokenizer"].unique()):
        a = r[(r["arm"] == arm_a) & (r["tokenizer"] == tok)].set_index("lang")["mean"]
        b = r[(r["arm"] == arm_b) & (r["tokenizer"] == tok)].set_index("lang")["mean"]
        common = sorted(set(a.index) & set(b.index))
        if len(common) < 3:
            continue
        rho = float(pd.Series(a[common]).rank().corr(pd.Series(b[common]).rank()))
        out.append(dict(tokenizer=tok, n_langs=len(common), spearman_rho=rho))
    return out


def compare(primary: str | Path, replication: str | Path | None, out: str | Path | None = None) -> dict:
    primary = Path(primary)
    sb, ss = _load(primary), _load(Path(replication) if replication else None)
    if sb is None:
        raise SystemExit(f"{primary}/summary.json not found: build the Bible arm first (python scripts/analyze.py)")
    outcome = ((sb.get("gates") or {}).get("decision") or {}).get("outcome")
    rows = [combine(h, *_hyp(sb, h), *_hyp(ss, h)) for h in HYPOTHESES]
    res = dict(
        rule="prereg section 2: supported only if both arms agree in direction; disagreement reported as such",
        gate_outcome=outcome,
        synthetic_required=outcome not in (None, "all_pass"),
        synthetic_build=str(replication) if ss is not None else None,
        synthetic_langs=(ss or {}).get("n_langs", {}).get("synth") if ss else None,
        hypotheses=rows, outside=OUTSIDE,
        ranking_agreement=ranking_agreement(primary) or (ranking_agreement(Path(replication)) if ss else []),
    )
    out = Path(out) if out else primary
    out.mkdir(parents=True, exist_ok=True)
    (out / "replication.json").write_text(json.dumps(res, indent=2))
    (out / "replication.md").write_text(markdown(res))
    return res


def _f(x) -> str:
    return "" if x is None else f"{x:+.3f}"


def markdown(res: dict) -> str:
    lines = ["## Bible arm vs synthetic arm (prereg section 2)", ""]
    if not res["synthetic_required"]:
        lines += [f"Gate outcome `{res['gate_outcome']}`: the synthetic arm is not required.", ""]
    if res["synthetic_build"] is None:
        lines += ["No synthetic-arm build yet: every verdict below is the Bible arm's alone and provisional.", ""]
    lines += [f"Rule: {res['rule']}.", "",
              "| hypothesis | Bible | synthetic | Bible est. | synthetic est. | same sign | status | note |",
              "|---|---|---|---|---|---|---|---|"]
    for r in res["hypotheses"]:
        ss = "" if r["same_sign"] is None else ("yes" if r["same_sign"] else "no")
        lines.append(f"| {r['hypothesis']} | {r['bible']} | {r['synthetic']} | {_f(r['bible_est'])} | "
                     f"{_f(r['synthetic_est'])} | {ss} | **{r['status']}** | {r['note']} |")
    for h, why in res["outside"].items():
        lines.append(f"| {h} | | | | | | outside the replication | {why} |")
    if res["ranking_agreement"]:
        lines += ["", "Exploratory: Spearman's rho between Bible and synthetic seed-averaged language rankings.", "",
                  "| tokenizer | languages | rho |", "|---|---|---|"]
        lines += [f"| {a['tokenizer']} | {a['n_langs']} | {a['spearman_rho']:.3f} |" for a in res["ranking_agreement"]]
    return "\n".join(lines) + "\n"
