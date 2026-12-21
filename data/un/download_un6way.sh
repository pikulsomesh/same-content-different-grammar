#!/usr/bin/env bash
# Download and unpack the six-way aligned subcorpus of the United Nations Parallel Corpus v1.0
# (Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016). Acknowledge the United Nations as the source.
#
# Usage: data/un/download_un6way.sh [DEST_DIR]        (default: data/raw/un)
#
# The archive is split into four parts of at most 1 GB each (UNv1.0.6way.tar.gz.00 .. .03).
# The official download page is https://www.un.org/dgacm/en/content/uncorpus/download
# If the default URL below stops working, copy the part links from that page and set
#   UN_6WAY_URL_TEMPLATE='https://.../{part}'   ({part} is replaced by the file name)
# or download the four parts by hand into DEST_DIR and rerun: existing parts are kept.
set -euo pipefail

DEST="${1:-data/raw/un}"
TEMPLATE="${UN_6WAY_URL_TEMPLATE:-https://conferences.unite.un.org/uncorpus/Home/DownloadFile?filename={part}}"
# un.org answers 403 to curl's default User-Agent and 200 to a browser one (checked on the Mac Mini, Dec 21).
UA="${UN_USER_AGENT:-Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15}"
PARTS=(UNv1.0.6way.tar.gz.00 UNv1.0.6way.tar.gz.01 UNv1.0.6way.tar.gz.02 UNv1.0.6way.tar.gz.03)

mkdir -p "$DEST"
cd "$DEST"

# Without an explicit template, read the part links off the official download page (the old
# conferences.unite.un.org address now returns an HTML page instead of the archive).
PAGE_URL="${UN_6WAY_PAGE_URL:-https://www.un.org/dgacm/en/content/uncorpus/download}"
declare -A FOUND=()
if [[ -z "${UN_6WAY_URL_TEMPLATE:-}" ]]; then
  if page=$(curl --fail --location -sS -A "$UA" "$PAGE_URL"); then
    while IFS= read -r href; do
      for part in "${PARTS[@]}"; do
        if [[ "$href" == *"$part"* && -z "${FOUND[$part]:-}" ]]; then
          [[ "$href" == /* && "$href" != //* ]] && href="https://www.un.org${href}"
          FOUND[$part]="${href//&amp;/&}"
        fi
      done
    done < <(grep -oiE 'href="[^"]+"' <<<"$page" | sed -E 's/^href="//I; s/"$//')
    for part in "${PARTS[@]}"; do echo "link for $part: ${FOUND[$part]:-not found on $PAGE_URL}"; done
  else
    echo "warning: could not read $PAGE_URL; falling back to the URL template" >&2
  fi
fi

for part in "${PARTS[@]}"; do
  if [[ -s "$part" ]]; then
    echo "have $part"
    continue
  fi
  url="${FOUND[$part]:-${TEMPLATE//\{part\}/$part}}"
  echo "fetching $part"
  # -C - resumes an interrupted download; --fail makes HTTP errors fatal.
  curl --fail --location -A "$UA" --retry 5 --retry-delay 10 -C - -o "$part.partial" "$url"
  # Guard against an HTML error page saved as data.
  if grep -qai '<html' <(head -c 512 "$part.partial"); then
    echo "error: $part looks like an HTML page, not data; check the URL ($url)" >&2
    grep -oiE '<title>[^<]*' "$part.partial" | head -1 >&2 || true
    rm -f "$part.partial"
    exit 1
  fi
  mv "$part.partial" "$part"
done

# Record checksums of what was downloaded (the UN does not publish official ones).
if command -v sha256sum >/dev/null; then SHA=(sha256sum); else SHA=(shasum -a 256); fi
"${SHA[@]}" "${PARTS[@]}" > UNv1.0.6way.parts.sha256
echo "checksums written to $DEST/UNv1.0.6way.parts.sha256"

if [[ ! -s 6way/UNv1.0.6way.en && ! -s UNv1.0.6way.en ]]; then
  echo "extracting (needs ~15 GB free)"
  cat "${PARTS[@]}" | tar -xzf -
fi

# Locate the extracted files and report line counts; every language must have the same count.
EN=$(find . -name 'UNv1.0.6way.en' | head -n 1)
if [[ -z "$EN" ]]; then
  echo "error: UNv1.0.6way.en not found after extraction" >&2
  exit 1
fi
DIR=$(dirname "$EN")
echo "six-way files in $DEST/${DIR#./}:"
wc -l "$DIR"/UNv1.0.6way.{ar,en,es,fr,ru,zh}
echo "next: python data/un/prepare_un_slices.py --src $DEST/${DIR#./}"
