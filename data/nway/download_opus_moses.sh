#!/usr/bin/env bash
# Download English-paired bitexts in Moses (plain text) format from OPUS (https://opus.nlpl.eu).
#
# Usage: data/nway/download_opus_moses.sh CORPUS VERSION LANG [LANG ...]
#   e.g. data/nway/download_opus_moses.sh OpenSubtitles v2018 tr fa hu fi ar ru zh_cn fr es
#
# Files go to data/raw/opus/<CORPUS>/<VERSION>/<pair>/ (override with OPUS_DEST).
# OPUS_UNZIP=0 keeps only the zip (build_pivot_nway.py reads it in place; saves disk on CI runners).
# OPUS names a pair by its two codes in alphabetical order (ar-en, en-tr, en-zh_cn).
# Check the corpus page on opus.nlpl.eu for the codes and versions available.
#
# OpenSubtitles: link to http://www.opensubtitles.org/ and cite Lison & Tiedemann (LREC 2016).
# OPUS does not own the text; do not redistribute derived slices.
set -euo pipefail

if [[ $# -lt 3 ]]; then
  sed -n '2,13p' "$0"
  exit 1
fi
CORPUS="$1"; VERSION="$2"; shift 2
PIVOT="${OPUS_PIVOT:-en}"
BASE="${OPUS_BASE_URL:-https://object.pouta.csc.fi}"
DEST="${OPUS_DEST:-data/raw/opus}/$CORPUS/$VERSION"

for lang in "$@"; do
  if [[ "$lang" < "$PIVOT" ]]; then pair="$lang-$PIVOT"; else pair="$PIVOT-$lang"; fi
  dir="$DEST/$pair"
  mkdir -p "$dir"
  zip="$dir/$pair.txt.zip"
  if [[ ! -s "$zip" ]]; then
    url="$BASE/OPUS-$CORPUS/$VERSION/moses/$pair.txt.zip"
    echo "fetching $url"
    curl --fail --location --retry 5 --retry-delay 10 -C - -o "$zip.partial" "$url"
    mv "$zip.partial" "$zip"
  fi
  if [[ "${OPUS_UNZIP:-1}" == 0 ]]; then
    echo "$pair: $(du -h "$zip" | cut -f1) zip (not unpacked)"
    continue
  fi
  if ! ls "$dir"/*."$pair"."$lang" >/dev/null 2>&1; then
    unzip -o -q "$zip" -d "$dir"
  fi
  echo "$pair: $(wc -l < "$(ls "$dir"/*."$pair"."$PIVOT" | head -n 1)") lines"
done
echo "next: python data/nway/build_pivot_nway.py --pairs $DEST --langs $* --measure"
