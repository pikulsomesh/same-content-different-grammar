"""Download the released-model weights that training runs left as GitHub Actions artifacts.

GitHub deletes these artifacts 90 days after the run, so fetch them before then. Downloads only; nothing
is published. Needs the ``gh`` CLI, signed in.

    python scripts/release/fetch_weights.py                    # report which releasable runs still have weights
    python scripts/release/fetch_weights.py --download         # unpack them into checkpoints/
    python scripts/release/hf_push.py --weights checkpoints --namespace <ns>   # then stage (dry run)

Only runs whose licence allows releasing weights are considered. An artifact is matched by name
(``weights-<arm>-<lang>-<tokenizer>-seed<k>``) and, where possible, by the git commit in the run's
``meta.json``; a commit mismatch is reported so it can be checked by hand.
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.release.export import WEIGHTS_FILE, find_runs  # noqa: E402
from scdg.release.licenses import load_audit, run_license  # noqa: E402

REPO = "pikulsomesh/same-content-different-grammar"
FILES = (WEIGHTS_FILE, "tokenizer.json", "framework.txt")


def gh(path: str) -> bytes:
    return subprocess.check_output(["gh", "api", path])


def list_artifacts(repo: str) -> list[dict]:
    out, page = [], 1
    while True:
        batch = json.loads(gh(f"repos/{repo}/actions/artifacts?per_page=100&page={page}"))["artifacts"]
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def pick(runs, artifacts: list[dict], audit: dict) -> list[dict]:
    """One row per releasable run: the artifact to fetch (or None) and whether its commit matches."""
    by_name: dict[str, list[dict]] = {}
    for a in artifacts:
        if not a.get("expired"):
            by_name.setdefault(a["name"], []).append(a)
    rows = []
    for r in runs:
        if run_license(r.arm, r.lang, audit)["release"] != "weights+metrics":
            continue
        cands = sorted(by_name.get(f"weights-{r.arm}-{r.lang}-{r.tag}", []), key=lambda a: a["created_at"])
        sha = r.meta.get("git_sha")
        same = [a for a in cands if (a.get("workflow_run") or {}).get("head_sha") == sha]
        art = (same or cands or [None])[-1]
        rows.append({"run": r, "artifact": art, "commit_matches": bool(same)})
    return rows


def unpack(blob: bytes, dest: Path) -> None:
    """Extract only the expected files, by base name, so an archive cannot write elsewhere."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            if name in FILES:
                (dest / name).write_bytes(z.read(name))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", default=str(ROOT / "results"))
    p.add_argument("--out", default=str(ROOT / "checkpoints"))
    p.add_argument("--repo", default=REPO)
    p.add_argument("--arms", nargs="*", default=None)
    p.add_argument("--download", action="store_true", help="fetch the files (default: report only)")
    args = p.parse_args(argv)

    audit = load_audit(ROOT / "release" / "bible_licenses.csv")
    rows = pick(find_runs(args.runs, args.arms), list_artifacts(args.repo), audit)
    have = [r for r in rows if r["artifact"]]
    size = sum(r["artifact"]["size_in_bytes"] for r in have)
    print(f"{len(rows)} releasable runs in {args.runs}: {len(have)} have a weights artifact ({size / 1e9:.2f} GB)")
    if have:
        print(f"earliest expiry: {min(r['artifact']['expires_at'] for r in have)}")
    for r in rows:
        run = r["run"]
        name = f"{run.arm}/{run.lang}/{run.tag}"
        if not r["artifact"]:
            print(f"  MISSING  {name}")
            continue
        if not r["commit_matches"]:
            print(f"  CHECK    {name}: artifact commit differs from meta.json git_sha")
        dest = Path(args.out) / run.arm / run.lang / run.tokenizer / f"seed{run.seed}"
        if args.download and not (dest / WEIGHTS_FILE).exists():
            unpack(gh(f"repos/{args.repo}/actions/artifacts/{r['artifact']['id']}/zip"), dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
