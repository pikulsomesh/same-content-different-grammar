#!/usr/bin/env python3
"""Interim analysis of the runs committed so far: the registered pipeline on the eligible runs, wrapped in a
page that says which runs it includes and that every conclusion is provisional.

    python scripts/interim.py                       # results/ -> build/interim/INTERIM.md (+ analysis/)
    python scripts/interim.py --no-confirmatory     # skip the R models (no R installed)

The "Analysis" workflow runs this on every push to results/ on main and publishes the page to
``interim/INTERIM.md`` on the ``progress`` branch, next to ``results/PROGRESS.md``.

Interim looks never change the registered plan: this script only selects runs and calls
``scdg.analysis.pipeline.run`` unchanged. A run is eligible when

* it is finished (``verse_bits.tsv`` committed, or a non-empty ``seed<k>.jsonl``);
* its arm is not a ``-dev`` / ``-pilot`` arm (checks only, never outcomes);
* it was not trained under the untagged-test override (``meta.json: untagged_test_override``);
* the commit it was trained from (``meta.json: git_sha``) descends from the ``prereg-v1`` tag. Held-out
  test-book results exist only for runs after the tag (prereg section 3); a run from before the tag, or
  whose commit cannot be found, is listed but left out. A run that records no commit (n-gram baselines
  written before they logged one) counts when the commit that first added its ``verse_bits.tsv`` to the
  repository descends from the tag: a result cannot be committed before it exists. Pilot arms, the one
  known pre-tag test scoring, are excluded by name either way.

Every other run under results/ is listed with the reason it was left out, so nothing is hidden.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from scdg.analysis import provenance  # noqa: E402
from scripts.progress import load_groups  # noqa: E402

PREREG_TAG = provenance.PREREG_TAG
SEED_RE = re.compile(r"^seed(\d+)(\.jsonl)?$")
EXCLUDED_ARM_SUFFIXES = ("-dev", "-pilot")

POST, POST_COMMITTED, PRE, UNKNOWN, NO_TAG, CHECK_ARM, UNFINISHED, OVERRIDE = (
    "post-tag", "post-tag (committed)", "pre-tag", "commit not found", "tag missing", "check arm", "unfinished",
    "untagged test override")
REASON = {
    PRE: "trained from a commit before the prereg-v1 tag",
    UNKNOWN: "training commit not recorded (and not committed after the tag) or not found in the repository",
    NO_TAG: "the prereg-v1 tag does not exist yet",
    CHECK_ARM: "dev/pilot arm (checks only, never an outcome)",
    UNFINISHED: "run unfinished (no verse_bits.tsv)",
    OVERRIDE: "test books scored under the untagged-test override (SCDG_ALLOW_UNTAGGED_TEST; tests and smoke runs only)",
}


@dataclass
class RunInfo:
    arm: str
    lang: str
    tokenizer: str
    seed: int
    path: Path
    git_sha: str | None
    eval_split: str | None
    status: str = ""
    untagged_override: bool = False

    @property
    def included(self) -> bool:
        return self.status in (POST, POST_COMMITTED)


# Tag and ancestry helpers live in the analysis package so the loader applies the same rule.
_git, tag_commit, _have_commit, descends_from = provenance._git, provenance.tag_commit, provenance._have_commit, \
    provenance.descends_from


def first_added(repo: Path, path: Path) -> str | None:
    """The commit that first added ``path`` (a run's verse_bits.tsv or seed<k>.jsonl) to the repository."""
    try:
        rel = path.resolve().relative_to(repo.resolve())
    except ValueError:
        return None
    shas = _git(repo, "log", "--diff-filter=A", "--format=%H", "--", str(rel)).stdout.split()
    return shas[-1] if shas else None


def scan(results: Path) -> list[RunInfo]:
    runs = []
    for p in sorted(results.glob("*/*/*/seed*")):
        m = SEED_RE.match(p.name)
        if not m or p.parent.name not in ("bpe", "byte"):
            continue
        arm, lang, tok = p.parent.parent.parent.name, p.parent.parent.name, p.parent.name
        meta = {}
        if p.is_dir() and (p / "meta.json").is_file():
            try:
                meta = json.loads((p / "meta.json").read_text())
            except json.JSONDecodeError:
                meta = {}
        runs.append(RunInfo(arm, lang, tok, int(m.group(1)), p, meta.get("git_sha"), meta.get("eval_split"),
                            untagged_override=bool(meta.get("untagged_test_override"))))
    return runs


def classify(runs: list[RunInfo], repo: Path, tag: str | None, fetch: bool = True) -> None:
    cache: dict[str, bool | None] = {}
    for r in runs:
        finished = (r.path / "verse_bits.tsv").is_file() if r.path.is_dir() else r.path.stat().st_size > 0
        if r.arm.endswith(EXCLUDED_ARM_SUFFIXES):
            r.status = CHECK_ARM
        elif not finished:
            r.status = UNFINISHED
        elif r.untagged_override:
            r.status = OVERRIDE
        elif tag is None:
            r.status = NO_TAG
        elif not r.git_sha:
            added = first_added(repo, r.path / "verse_bits.tsv" if r.path.is_dir() else r.path)
            r.status = POST_COMMITTED if added and descends_from(repo, added, tag, fetch=False) else UNKNOWN
        else:
            if r.git_sha not in cache:
                cache[r.git_sha] = descends_from(repo, r.git_sha, tag, fetch=fetch)
            d = cache[r.git_sha]
            r.status = UNKNOWN if d is None else POST if d else PRE


def link_included(runs: list[RunInfo], dest: Path) -> int:
    """A results tree with only the eligible runs (symlinks), for the unchanged pipeline."""
    n = 0
    for r in runs:
        if not r.included:
            continue
        target = dest / r.arm / r.lang / r.tokenizer / r.path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.symlink_to(r.path.resolve(), target_is_directory=r.path.is_dir())
        n += 1
    return n


def _table(header: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return out


def completeness(runs: list[RunInfo], repo: Path, manifest: Path) -> list[str]:
    """Per expected-run group: eligible runs vs expected. An arm is complete only at 100%."""
    groups = load_groups(manifest, repo)
    eligible = {(r.arm, r.lang, r.tokenizer, r.seed) for r in runs if r.included}
    rows = []
    for g in groups:
        n = sum(k in eligible for k in g.keys)
        total = len(g.keys)
        state = "complete" if total and n == total else ("not started" if n == 0 else "**partial, provisional**")
        rows.append([g.name + (" *(later)*" if g.later else ""), ", ".join(g.arms), f"{n} / {total}", state])
    return _table(["Group", "Arm", "Eligible runs", "State"], rows)


def included_summary(runs: list[RunInfo]) -> list[str]:
    by: dict[tuple, list[RunInfo]] = {}
    for r in runs:
        if r.included:
            by.setdefault((r.arm, r.tokenizer), []).append(r)
    rows = []
    for (arm, tok), rs in sorted(by.items()):
        langs = sorted({r.lang for r in rs})
        rows.append([arm, tok, len(rs), len(langs), ", ".join(langs)])
    return _table(["Arm", "Tokenizer", "Runs", "Languages", "Language codes"], rows) if rows else ["_None._"]


def excluded_list(runs: list[RunInfo]) -> list[str]:
    ex = [r for r in runs if not r.included]
    if not ex:
        return ["_None: every run under results/ is in the analysis._"]
    rows = [[r.arm, r.lang, r.tokenizer, r.seed, (r.git_sha or "—")[:10], REASON.get(r.status, r.status)] for r in ex]
    return _table(["Arm", "Language", "Tokenizer", "Seed", "Commit", "Left out because"], rows)


def _report_body(report: Path, prefix: str) -> list[str]:
    """report.md with its title demoted and figure links pointed at the published folder."""
    lines = report.read_text(encoding="utf-8").splitlines()
    out = []
    for ln in lines:
        if ln.startswith("# "):
            continue
        if ln.startswith("#"):
            ln = "#" + ln
        ln = re.sub(r"\]\((figures/|tables/)", rf"]({prefix}\1", ln)
        out.append(ln)
    return out


def write_runs_csv(runs: list[RunInfo], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["arm", "lang", "tokenizer", "seed", "git_sha", "eval_split", "status", "included"])
        for r in runs:
            w.writerow([r.arm, r.lang, r.tokenizer, r.seed, r.git_sha or "", r.eval_split or "", r.status,
                        int(r.included)])


def build(repo: Path, results: Path, out: Path, *, n_boot: int, confirmatory: bool, figures: bool,
          manifest: Path, main_sha: str | None, fetch: bool = True) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    tag = tag_commit(repo)
    runs = scan(results)
    classify(runs, repo, tag, fetch=fetch)
    write_runs_csv(runs, out / "runs_considered.csv")
    n_inc = link_included(runs, out / "results_included")

    summary, error = None, None
    if n_inc:
        from scdg.analysis import pipeline
        try:
            summary = pipeline.run(out / "results_included", "auto", out / "analysis", n_boot=n_boot,
                                   make_figures=figures, confirmatory=confirmatory, repo=repo)
        except Exception:  # the page still says what is in and what failed
            error = traceback.format_exc()
            print(error, file=sys.stderr)
    # Synthetic arm (prereg section 2 replication of H1-H4): the same pipeline with arm "synth", then the agreement
    # rule against the Bible build. Without synthetic runs the table still shows every verdict as Bible-only.
    synth_summary, replication = None, None
    if summary is not None and not error:
        from scdg.analysis import pipeline, replication as replication_mod
        try:
            if (out / "results_included" / "synth").is_dir():
                synth_summary = pipeline.run(out / "results_included", "auto", out / "analysis-synth", arm="synth",
                                             n_boot=n_boot, make_figures=figures, confirmatory=confirmatory,
                                             repo=repo)
            replication = replication_mod.compare(out / "analysis",
                                                  out / "analysis-synth" if synth_summary is not None else None)
        except Exception:
            error = traceback.format_exc()
            print(error, file=sys.stderr)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sha = (main_sha or "")[:10] or "working tree"
    md = [
        "# Interim analysis (provisional)",
        "",
        "> **Provisional.** Conclusions here are interim looks at an incomplete study. No gate verdict, "
        "ranking or hypothesis result is final until every run of its arm is in (see *Arm completeness*). "
        "Interim looks do not change the registered plan: this page runs the frozen pipeline "
        "(`scripts/analyze.py`, `src/scdg/analysis/`) unchanged on the eligible runs.",
        "",
        f"Generated {now} by `scripts/interim.py` from `results/` at main `{sha}`.",
        "",
        f"Pre-registration tag `{PREREG_TAG}`: "
        + (f"`{tag[:10]}`. Only runs trained from that commit or later are included (held-out test-book "
           "results exist only after the tag)." if tag else
           "**not created yet.** Held-out test-book results only count for runs trained after the tag, so no "
           "run is included until it exists."),
        "",
        f"Runs found under results/: {len(runs)}; included: **{n_inc}**; left out: {len(runs) - n_inc}. "
        "Per-run list: [`runs_considered.csv`](runs_considered.csv).",
        "",
        "## Arm completeness",
        "",
        *completeness(runs, repo, manifest),
        "",
        "## Runs included",
        "",
        *included_summary(runs),
        "",
        "## Runs left out",
        "",
        *excluded_list(runs),
        "",
    ]
    if error:
        md += ["## Analysis build failed", "", "```", error.strip()[-3000:], "```", ""]
    elif summary is None:
        md += ["## Analysis", "", "_Nothing to analyse yet._", ""]
    else:
        md += ["## Analysis of the included runs", ""]
        md += _report_body(out / "analysis" / "report.md", "analysis/")
        if replication is not None and replication["synthetic_required"]:
            md += ["", *_report_body(out / "analysis" / "replication.md", "analysis/"), ""]
        if synth_summary is not None:
            md += ["## Synthetic arm (replication build)", ""]
            md += _report_body(out / "analysis-synth" / "report.md", "analysis-synth/")
    (out / "INTERIM.md").write_text("\n".join(md).rstrip() + "\n", encoding="utf-8")
    status = dict(generated=now, main_sha=main_sha, tag=tag, n_runs=len(runs), n_included=n_inc,
                  error=bool(error), gate=((summary or {}).get("gates") or {}).get("decision", {}).get("outcome"))
    (out / "interim.json").write_text(json.dumps(status, indent=2) + "\n")
    return status


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--results", default="results")
    ap.add_argument("--manifest", default="configs/expected_runs.yaml")
    ap.add_argument("--out", default="build/interim")
    ap.add_argument("--n-boot", type=int, default=2000, help="bootstrap draws (registered value: 2000)")
    ap.add_argument("--no-confirmatory", action="store_true", help="skip the R models")
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--no-fetch", action="store_true", help="do not fetch unknown training commits")
    a = ap.parse_args(argv)
    repo = Path(a.repo).resolve()
    main_sha = os.environ.get("GITHUB_SHA") or _git(repo, "rev-parse", "HEAD").stdout.strip() or None
    st = build(repo, repo / a.results, Path(a.out), n_boot=a.n_boot, confirmatory=not a.no_confirmatory,
               figures=not a.no_figures, manifest=repo / a.manifest, main_sha=main_sha, fetch=not a.no_fetch)
    print(json.dumps(st))
    return 1 if st["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
