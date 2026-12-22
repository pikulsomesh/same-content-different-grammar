#!/usr/bin/env bash
# Fetch the assembled synthetic corpus (arm `synth`) onto a hosted runner, check it against its manifest, and make
# sure every document fits the frozen context (scripts/launch/synth_preflight.py). Nothing here calls a generator
# or costs money.
#
# The corpus is built off the runners (notebooks/synth_corpus_colab.ipynb, or scripts/synth.py corpus-assemble) and
# uploaded once as asset `synth-corpus.tar.gz` of the GitHub release named by $1 (default synth-corpus-v1); see
# docs/synthetic-handoff.md. Two tarball layouts are accepted:
#   flat (the Colab notebook: tar -C <assembled> .):  ./manifest.json ./<lang>/{train,dev,test}{.txt,_ids.txt} ./_names/
#   nested (tar -C data/processed synth):             synth/manifest.json synth/<lang>/...
#
#   bash scripts/launch/build_synth.sh [release-tag] [tarball]   # writes data/processed/synth/<lang>/
#
# A local tarball as $2 skips the download (checks on a laptop or the Mac Mini).
set -euo pipefail
TAG=${1:-synth-corpus-v1}
LOCAL=${2:-}
REPO=${GITHUB_REPOSITORY:-pikulsomesh/same-content-different-grammar}
OUT=data/processed/synth
TMP=${RUNNER_TEMP:-$(mktemp -d)}
TGZ="$TMP/synth-corpus.tar.gz"

if [ -n "$LOCAL" ]; then
  cp "$LOCAL" "$TGZ"
else
  gh release download "$TAG" --repo "$REPO" --pattern 'synth-corpus.tar.gz' --dir "$TMP" --clobber 2>/dev/null \
    || gh api "repos/$REPO/releases/tags/$TAG" --jq '.assets[] | select(.name=="synth-corpus.tar.gz") | .url' \
       | xargs -I{} curl -fsSL -H "Accept: application/octet-stream" -H "Authorization: Bearer $GH_TOKEN" -o "$TGZ" {}
fi
[ -s "$TGZ" ] || { echo "::error::no synth-corpus.tar.gz in release $TAG of $REPO (docs/synthetic-handoff.md)"; exit 1; }
echo "synth-corpus.tar.gz sha256 $(sha256sum "$TGZ" | cut -d' ' -f1), $(du -h "$TGZ" | cut -f1)"

X="$TMP/synth-extract"
rm -rf "$X" "$OUT" && mkdir -p "$X" "$(dirname "$OUT")"
tar -C "$X" -xzf "$TGZ"
if [ -f "$X/manifest.json" ]; then mv "$X" "$OUT"
elif [ -f "$X/synth/manifest.json" ]; then mv "$X/synth" "$OUT"
else echo "::error::manifest.json not found at the top of the tarball or under synth/"; exit 1
fi

python - "$OUT" <<'PY'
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
print(f"synth corpus: {len(langs)} languages, {n} files checked, {len(bad)} mismatches; "
      f"kept {m.get('kept')} of {m.get('specs')} specs, units {m.get('units')}, generator {m.get('generator_model')}")
sys.exit(1 if bad or not langs else 0)
PY
python scripts/launch/synth_preflight.py "$OUT" --config configs/bible.yaml
du -sh "$OUT"
