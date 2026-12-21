#!/usr/bin/env bash
# OpenSubtitles scale set, end to end: OPUS download -> 10-language English-pivot corpus -> nested
# 5 MB / 15 MB slices with parallel, leak-checked held-out movies -> trainer directories for the arms
# os-5mb and os-smax (S_max = 15 MB, pre-registration §3).
#
# Usage: data/nway/build_opensubs.sh [OUT]          (default OUT: data/processed/opensubs)
# Writes OUT/os-5mb/<lang>/ and OUT/os-smax/<lang>/ (train.txt, test.txt, test_ids.txt, dev.txt,
# dev_ids.txt), OUT/slices/manifest.json and OUT/layout.json. Each step is skipped when its output
# exists, so a rerun after a failure resumes. Needs network access to object.pouta.csc.fi (OPUS):
# GitHub-hosted runners and the Mac Mini have it; the cloud build containers do not.
#
# Environment: OPUS_DEST (raw downloads, default data/raw/opus), NWAY_DIR (default data/raw/nway),
# OS_TEST_SIZE / OS_VALID_SIZE (held-out English bytes, default 1MB / 0.5MB).
#
# Terms: OPUS gives no license for OpenSubtitles. Cite Lison & Tiedemann (LREC 2016), link to
# http://www.opensubtitles.org/, and never commit or upload the text (results and manifests only).
set -euo pipefail
OUT=${1:-data/processed/opensubs}
OPUS=${OPUS_DEST:-data/raw/opus}
NWAY=${NWAY_DIR:-data/raw/nway}
PY=${PYTHON:-python3}  # macOS has no bare `python`
# Persian has the smallest pair, so it goes first (row order and memory follow the first pair).
LANGS=(fa tr hu fi ar ru zh_cn fr es)

if [ ! -s "$NWAY/os.ids" ]; then
  OPUS_UNZIP=0 OPUS_DEST="$OPUS" bash data/nway/download_opus_moses.sh OpenSubtitles v2018 "${LANGS[@]}"
  "$PY" data/nway/build_pivot_nway.py --pairs "$OPUS/OpenSubtitles/v2018" --langs "${LANGS[@]}" \
      --out "$NWAY" --name os
fi

if [ ! -s "$OUT/slices/manifest.json" ]; then
  "$PY" data/un/prepare_un_slices.py --src "$NWAY" --prefix os \
      --langs en "${LANGS[@]}" --out "$OUT/slices" \
      --sizes 5MB 15MB --test-size "${OS_TEST_SIZE:-1MB}" --valid-size "${OS_VALID_SIZE:-0.5MB}" \
      --source-name "OpenSubtitles v2018 via OPUS (Lison & Tiedemann, LREC 2016), English-pivot 10-way" \
      --acknowledgement "http://www.opensubtitles.org/"
fi

"$PY" data/nway/layout_arms.py --slices "$OUT/slices" --out "$OUT" \
    --arm os-5mb=train_5MB --arm os-smax=train_15MB
du -sh "$OUT"
