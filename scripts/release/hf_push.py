"""Stage trained runs for Hugging Face and, only when asked explicitly, upload them.

Dry run (default; no network, no token needed):

    python scripts/release/hf_push.py --runs results --namespace <hf-user-or-org>

Upload (needs HF_TOKEN in the environment and the namespace typed twice):

    HF_TOKEN=... python scripts/release/hf_push.py --runs results --namespace NS --upload --confirm NS

Repositories are created **private** unless ``--public`` is passed, so a first upload can be checked on
the Hub before anyone else sees it. Weights are staged only for runs whose training-text license allows it
(see release/LICENSES.md); every run's metrics go to the ``scdg-results`` dataset.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from scdg.release.export import stage  # noqa: E402
from scdg.release.licenses import load_audit  # noqa: E402

DEFAULT_AUDIT = ROOT / "release" / "bible_licenses.csv"


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


def upload(staging: Path, namespace: str, public: bool, only: set[str] | None) -> None:
    from huggingface_hub import HfApi

    token = os.environ.get("HF_TOKEN")
    if not token:
        sys.exit("HF_TOKEN is not set; nothing uploaded.")
    api = HfApi(token=token)
    targets = [("model", p) for p in sorted((staging / "models").glob("*"))]
    targets += [("dataset", p) for p in sorted((staging / "datasets").glob("*"))]
    for repo_type, folder in targets:
        if only and folder.name not in only:
            continue
        repo_id = f"{namespace}/{folder.name}"
        api.create_repo(repo_id, repo_type=repo_type, private=not public, exist_ok=True)
        if public:  # an existing private repository is made public only when --public is given
            api.update_repo_settings(repo_id, repo_type=repo_type, private=False)
        api.upload_folder(folder_path=str(folder), repo_id=repo_id, repo_type=repo_type,
                          commit_message="Upload from scripts/release/hf_push.py")
        print(f"uploaded {repo_type} {repo_id}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runs", default=str(ROOT / "results"), help="root holding <arm>/<lang>/<tok>/seed<k>/ run dirs")
    p.add_argument("--weights", default=None, help="optional root with checkpoints in the same layout")
    p.add_argument("--audit", default=str(DEFAULT_AUDIT), help="Bible license audit CSV")
    p.add_argument("--arms", nargs="*", default=None)
    p.add_argument("--staging", default=str(ROOT / "release" / "_staging"))
    p.add_argument("--namespace", default="<namespace>", help="Hugging Face user or organization")
    p.add_argument("--only", nargs="*", default=None, help="upload only these repository names")
    p.add_argument("--require-weights", action="store_true", help="fail if a releasable run has no checkpoint")
    p.add_argument("--upload", action="store_true", help="actually upload (default: dry run)")
    p.add_argument("--confirm", default=None, help="must equal --namespace when --upload is given")
    p.add_argument("--public", action="store_true", help="create public repositories (default private)")
    args = p.parse_args(argv)

    audit = load_audit(args.audit) if Path(args.audit).exists() else {}
    plan = stage(args.runs, args.staging, bible_audit=audit, arms=args.arms, weights_root=args.weights,
                 require_weights=args.require_weights)
    tiers: dict[str, int] = {}
    for r in plan["runs"]:
        tiers[r["release"]] = tiers.get(r["release"], 0) + 1
    print(f"{len(plan['runs'])} runs: " + ", ".join(f"{k} {v}" for k, v in sorted(tiers.items())))
    for name, info in sorted(plan["models"].items()):
        print(f"  model   {args.namespace}/{name}  [{info['license']}]  {info['files']} files, {human(info['bytes'])}")
    for name, info in sorted(plan["datasets"].items()):
        print(f"  dataset {args.namespace}/{name}  [{info.get('license', '-')}]  {info['files']} files, {human(info['bytes'])}")
    for msg in plan["problems"]:
        print(f"  WARNING {msg}")
    print(f"staged in {args.staging} (plan.json lists every decision)")

    if not args.upload:
        print("dry run: nothing uploaded. Add --upload --confirm <namespace> to publish.")
        return 0
    if args.namespace.startswith("<") or args.confirm != args.namespace:
        sys.exit("--upload needs a real --namespace and --confirm equal to it; nothing uploaded.")
    upload(Path(args.staging), args.namespace, args.public, set(args.only) if args.only else None)
    print(json.dumps({"public": args.public}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
