#!/usr/bin/env bash
# Fetch the assembled synthetic corpus (arm `synth`) onto a hosted runner and check it against its manifest.
# The corpus is built once, off the runners (scripts/synth.py corpus-assemble on the Mac Mini or wherever the
# generator ran), packed with `tar -C data/processed -czf synth-corpus.tar.gz synth`, and uploaded as an asset
# of the GitHub release named by $1 (default synth-corpus-v1). Nothing here calls a generator or costs money.
#
#   bash scripts/launch/build_synth.sh [release-tag]       # writes data/processed/synth/<lang>/
set -euo pipefail
TAG=${1:-synth-corpus-v1}
REPO=${GITHUB_REPOSITORY:-pikulsomesh/same-content-different-grammar}
OUT=data/processed
mkdir -p "$OUT"
gh release download "$TAG" --repo "$REPO" --pattern 'synth-corpus.tar.gz' --dir "$RUNNER_TEMP" --clobber 2>/dev/null \
  || gh api "repos/$REPO/releases/tags/$TAG" --jq '.assets[] | select(.name=="synth-corpus.tar.gz") | .url' \
     | xargs -I{} curl -fsSL -H "Accept: application/octet-stream" -H "Authorization: Bearer $GH_TOKEN" -o "$RUNNER_TEMP/synth-corpus.tar.gz" {}
tar -C "$OUT" -xzf "$RUNNER_TEMP/synth-corpus.tar.gz"
python - "$OUT/synth" <<'PY'
import hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
m = json.loads((root / "manifest.json").read_text())
bad, n = [], 0
for lang, files in m.get("sha256", {}).items():  # {lang: {split: sha256 of <split>.txt}}
    for split, sha in files.items():
        n += 1
        p = root / lang / f"{split}.txt"
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != sha:
            bad.append(f"{lang}/{split}.txt")
langs = sorted(d.name for d in root.iterdir() if (d / "train.txt").exists())
print(f"synth corpus: {len(langs)} languages, {n} files checked, {len(bad)} mismatches")
sys.exit(1 if bad or not langs else 0)
PY
