"""Write a markdown status table of every expected training run: done, running, failed and missing.

Expected runs come from ``configs/expected_runs.yaml`` (which reads its language lists from
``data/bible/selection.csv``, ``extras.csv`` and ``robustness12.csv``). A run is
``results/<arm>/<lang>/<tokenizer>/seed<k>/``:

* **done**: ``verse_bits.tsv`` (or a single ``seed<k>.jsonl``) is committed;
* **partial**: the run directory exists without ``verse_bits.tsv`` (collected after a failed or
  timed-out job), counted as failed;
* **running** / **failed** / **finished**: with ``--github``, the latest "Train matrix" job for the run is
  queued or in progress, ended in failure, timeout or cancellation, or succeeded but its metrics are not
  committed to ``results/`` yet (GitHub REST API, ``GITHUB_TOKEN``);
* **missing**: none of the above.

    python scripts/progress.py                          # local results/ only, markdown to stdout
    python scripts/progress.py --github --out results/PROGRESS.md

The hourly "Run progress" workflow publishes the output to ``results/PROGRESS.md`` on the
``progress`` branch.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

DONE, FINISHED, RUNNING, FAILED, PARTIAL, MISSING = "done", "finished", "running", "failed", "partial", "missing"
SYMBOL = {DONE: "✅", FINISHED: "📦", RUNNING: "🔄", FAILED: "❌", PARTIAL: "⚠️", MISSING: "·"}
JOB_RE = re.compile(r"^(?P<arm>\S+) (?P<lang>\S+) (?P<tok>bpe|byte) s(?P<seed>\d+)$")
SEED_DIR_RE = re.compile(r"^seed(\d+)(\.jsonl)?$")

Key = tuple  # (arm, lang, tokenizer, seed)


def parse_langs(spec, root: Path) -> list[str]:
    """Comma list or ``@<csv>:<column>``, as in scripts/launch/plan.py; a YAML list also works."""
    if isinstance(spec, list):
        return [str(x).strip() for x in spec if str(x).strip()]
    spec = str(spec).strip()
    if spec.startswith("@"):
        path, _, column = spec[1:].partition(":")
        with open(root / path, encoding="utf-8", newline="") as f:
            langs = [r[column or "lang"].strip() for r in csv.DictReader(f)]
    else:
        langs = [x.strip() for x in spec.split(",")]
    return [x for x in langs if x and not x.startswith("#")]


@dataclass
class Group:
    name: str
    arms: list[str]
    langs: list[str]
    tokenizers: list[str]
    seeds: list[int]
    later: bool = False
    keys: list[Key] = field(default_factory=list)

    def __post_init__(self):
        self.keys = [(a, l, t, s) for l in self.langs for a in self.arms for t in self.tokenizers for s in self.seeds]


def load_groups(manifest: Path, root: Path) -> list[Group]:
    cfg = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    groups = []
    for g in cfg["groups"]:
        arms = g["arm"] if isinstance(g["arm"], list) else [g["arm"]]
        groups.append(Group(g["name"], [str(a) for a in arms], parse_langs(g["langs"], root),
                            [str(t) for t in g["tokenizers"]], [int(s) for s in g["seeds"]], bool(g.get("later"))))
    return groups


def scan_results(results: Path) -> dict[Key, str]:
    """Status of every run found under results/: done or partial."""
    found: dict[Key, str] = {}
    if not results.is_dir():
        return found
    for tok_dir in results.glob("*/*/*"):
        if not tok_dir.is_dir() or tok_dir.name not in ("bpe", "byte"):
            continue
        arm, lang, tok = tok_dir.parent.parent.name, tok_dir.parent.name, tok_dir.name
        for p in tok_dir.iterdir():
            m = SEED_DIR_RE.match(p.name)
            if not m:
                continue
            key = (arm, lang, tok, int(m.group(1)))
            if m.group(2):  # seed<k>.jsonl
                st = DONE if p.is_file() and p.stat().st_size > 0 else PARTIAL
            elif p.is_dir():
                st = DONE if (p / "verse_bits.tsv").is_file() else PARTIAL
            else:
                continue
            if found.get(key) != DONE:
                found[key] = st
    return found


def _get(url: str, token: str | None):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "X-GitHub-Api-Version": "2022-11-28"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def github_jobs(repo: str, token: str | None, days: int = 14, max_runs: int = 40,
                workflow: str = "train-matrix.yml", api: str = "https://api.github.com") -> dict[Key, str]:
    """Latest job state per run from recent Train matrix workflow runs: running or failed (or done)."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    runs = _get(f"{api}/repos/{repo}/actions/workflows/{workflow}/runs?per_page={max_runs}", token)["workflow_runs"]
    latest: dict[Key, tuple[str, str]] = {}
    for run in runs:
        if datetime.fromisoformat(run["created_at"].replace("Z", "+00:00")) < since:
            continue
        page = 1
        while True:
            jobs = _get(f"{api}/repos/{repo}/actions/runs/{run['id']}/jobs?filter=latest&per_page=100&page={page}",
                        token)["jobs"]
            for j in jobs:
                m = JOB_RE.match(j["name"])
                if not m:
                    continue
                key = (m["arm"], m["lang"], m["tok"], int(m["seed"]))
                st = job_status(j["status"], j.get("conclusion"))
                if st is None:
                    continue
                when = j.get("started_at") or j.get("created_at") or run["created_at"]
                if key not in latest or when > latest[key][0]:
                    latest[key] = (when, st)
            if len(jobs) < 100:
                break
            page += 1
    return {k: st for k, (_, st) in latest.items()}


def job_status(status: str, conclusion: str | None) -> str | None:
    if status in ("queued", "in_progress", "waiting", "pending", "requested"):
        return RUNNING
    if conclusion in ("failure", "timed_out", "cancelled", "startup_failure"):
        return FAILED
    if conclusion == "success":
        return FINISHED  # succeeded; the results commit may still be pending
    return None  # skipped, neutral


def resolve(key: Key, on_disk: dict[Key, str], jobs: dict[Key, str]) -> str:
    disk = on_disk.get(key)
    if disk == DONE:
        return DONE
    job = jobs.get(key)
    if job == RUNNING:
        return RUNNING
    if job == FAILED:
        return FAILED
    if disk == PARTIAL:
        return PARTIAL
    if job == FINISHED:
        return FINISHED
    return MISSING


def _count(states: list[str]) -> dict[str, int]:
    c = {s: 0 for s in SYMBOL}
    for s in states:
        c[s] += 1
    return c


def _pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "–"


def render(groups: list[Group], on_disk: dict[Key, str], jobs: dict[Key, str], *, now: str,
           github_note: str) -> str:
    status = {k: resolve(k, on_disk, jobs) for g in groups for k in g.keys}
    out = ["# Run progress", "",
           (f"Generated {now} by `scripts/progress.py` from `configs/expected_runs.yaml` and `results/` "
            f"on main. {github_note}"), "",
           ("Legend: ✅ done (verse_bits.tsv committed) · 📦 job succeeded, results not committed yet · "
            "🔄 running or queued · ❌ last job failed · ⚠️ partial results committed (job died) · `·` not started"), ""]

    req = [status[k] for g in groups if not g.later for k in g.keys]
    c = _count(req)
    out += [(f"**Required runs: {c[DONE]} of {len(req)} done ({_pct(c[DONE], len(req))})**, "
             f"{c[FINISHED]} finished awaiting commit, {c[RUNNING]} running, {c[FAILED] + c[PARTIAL]} failed, "
             f"{c[MISSING]} not started."), ""]

    out += ["| Group | Arm | Tokenizers | Seeds | Expected | Done | Awaiting commit | Running | Failed | Missing | Done % |",
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for g in groups:
        c = _count([status[k] for k in g.keys])
        name = f"[{g.name}](#{_anchor(g.name)})" + (" *(later)*" if g.later else "")
        out.append(f"| {name} | {', '.join(g.arms)} | {', '.join(g.tokenizers)} | "
                   f"{','.join(map(str, g.seeds))} | {len(g.keys)} | {c[DONE]} | {c[FINISHED]} | {c[RUNNING]} | "
                   f"{c[FAILED] + c[PARTIAL]} | {c[MISSING]} | {_pct(c[DONE], len(g.keys))} |")
    out.append("")

    failed = [k for g in groups for k in g.keys if status[k] in (FAILED, PARTIAL)]
    if failed:
        out += ["## Failed runs", "", "Re-dispatch the Train matrix workflow for these (it skips finished runs).", ""]
        for arm, lang, tok, seed in sorted(set(failed)):
            note = " (partial results committed)" if status[(arm, lang, tok, seed)] == PARTIAL else ""
            out.append(f"- `{arm}/{lang}/{tok}/seed{seed}`{note}")
        out.append("")

    for g in groups:
        out += [f"## {g.name}", ""]
        cols = [(a, t, s) for a in g.arms for t in g.tokenizers for s in g.seeds]
        head = [(f"{a} " if len(g.arms) > 1 else "") + f"{t} s{s}" for a, t, s in cols]
        out += ["| Language | " + " | ".join(head) + " | Done |",
                "| --- | " + " | ".join([":-:"] * len(cols)) + " | ---: |"]
        for lang in g.langs:
            cells = [status[(a, lang, t, s)] for a, t, s in cols]
            out.append(f"| {lang} | " + " | ".join(SYMBOL[x] for x in cells) +
                       f" | {sum(x == DONE for x in cells)}/{len(cells)} |")
        out.append("")

    expected = {k for g in groups for k in g.keys}
    extra = sorted(k for k in set(on_disk) | set(jobs) if k not in expected)
    if extra:
        out += ["## Other runs (not in configs/expected_runs.yaml)", "",
                "| Arm | Language | Tokenizer | Seed | Status |", "| --- | --- | --- | ---: | :-: |"]
        out += [f"| {a} | {l} | {t} | {s} | {SYMBOL[resolve((a, l, t, s), on_disk, jobs)]} |" for a, l, t, s in extra]
        out.append("")
    return "\n".join(out)


def _anchor(name: str) -> str:
    s = re.sub(r"[^\w\- ]", "", name.lower()).strip()
    return s.replace(" ", "-")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", default=".", help="repository root")
    p.add_argument("--manifest", default="configs/expected_runs.yaml")
    p.add_argument("--results", default="results")
    p.add_argument("--github", action="store_true", help="also read job states from the Train matrix workflow")
    p.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "pikulsomesh/same-content-different-grammar"))
    p.add_argument("--days", type=int, default=14, help="with --github: workflow runs from the last N days")
    p.add_argument("--out", default="-")
    a = p.parse_args(argv)
    root = Path(a.root)
    groups = load_groups(root / a.manifest, root)
    on_disk = scan_results(root / a.results)
    jobs, note = {}, "Job states from GitHub were not read (local results only)."
    if a.github:
        try:
            jobs = github_jobs(a.repo, os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"), days=a.days)
            note = f"Running and failed states come from Train matrix jobs of the last {a.days} days."
        except (OSError, ValueError, KeyError) as e:  # the page still renders without the API
            note = f"Reading job states from GitHub failed ({type(e).__name__}); local results only."
            print(f"warning: {e}", file=sys.stderr)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    md = render(groups, on_disk, jobs, now=now, github_note=note)
    if a.out == "-":
        sys.stdout.write(md + "\n")
    else:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md + "\n", encoding="utf-8")
        req = [k for g in groups if not g.later for k in g.keys]
        n_done = sum(resolve(k, on_disk, jobs) == DONE for k in req)
        print(f"{n_done}/{len(req)} required runs done -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
