#!/usr/bin/env bash
# Fetch the pinned typology sources into $1 (default: .cache/typology).
# Commits are pinned so the tables rebuild byte-for-byte; bump them in a PR.
set -euo pipefail
DEST="${1:-.cache/typology}"
mkdir -p "$DEST"

fetch() {  # name url commit
  local name=$1 url=$2 commit=$3
  if [ ! -d "$DEST/$name/.git" ]; then
    git init -q "$DEST/$name"
    git -C "$DEST/$name" remote add origin "$url"
  fi
  git -C "$DEST/$name" fetch -q --depth 1 origin "$commit"
  git -C "$DEST/$name" checkout -q FETCH_HEAD
}

fetch wals      https://github.com/cldf-datasets/wals.git            81298aa26d01fdc11b769bcc7fa87ad9e43d7ccd
fetch grambank  https://github.com/grambank/grambank.git             37f73da55cf8b426c82383f46a972bc59ce6cf76
fetch glottolog https://github.com/glottolog/glottolog-cldf.git      84977fcab99ddca540550ba99984a32e908a7fcf
fetch bp        https://github.com/catherinearnett/byte-premium-tool.git 7652fb5dd84077ce9ebd1a736d725b4b1938aad0
pip install -q "lang2vec==1.1.2"
echo "sources ready in $DEST"
