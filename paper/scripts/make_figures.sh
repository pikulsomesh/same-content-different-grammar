#!/usr/bin/env bash
# Copy the analysis figures into paper/figures/ and record where they came from.
#
#   paper/scripts/make_figures.sh          # placeholders: simulated results (scripts/analyze.py --fake)
#   paper/scripts/make_figures.sh --real   # real results: scripts/analyze.py over results/
#
# Run from anywhere. The paper includes figures/<name>.pdf only; figures/SOURCE records whether they
# are simulated. main.tex reads \simfigstrue/\simfigsfalse from figures/source.tex, so a build with
# \draftfalse fails while any figure is still simulated.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"
mode=fake
[[ "${1:-}" == "--real" ]] && mode=real
if [[ $mode == fake ]]; then
  python scripts/analyze.py --fake --no-confirmatory
  src=build/fake-analysis
else
  python scripts/analyze.py
  src=build/analysis
fi
dst=paper/figures
mkdir -p "$dst"
names=(fig0_h1b_scale fig1_learning_curves fig2_rankings fig3_tokenizer_agreement fig4a_scale_un
       fig4b_scale_opensubtitles fig5_counterfactual fig6_ngram_baseline)
for n in "${names[@]}"; do
  if [[ -f "$src/figures/$n.pdf" ]]; then
    cp "$src/figures/$n.pdf" "$dst/$n.pdf"
  else
    echo "missing $src/figures/$n.pdf (no data for it yet); the paper keeps the old file" >&2
  fi
done
sha="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
if [[ $mode == fake ]]; then
  echo '\simfigstrue' > "$dst/source.tex"
  printf 'SIMULATED: scripts/analyze.py --fake at commit %s (%s). Placeholders, not results.\n' "$sha" "$(date -u +%F)" > "$dst/SOURCE"
else
  echo '\simfigsfalse' > "$dst/source.tex"
  printf 'REAL: scripts/analyze.py over results/ at commit %s (%s).\n' "$sha" "$(date -u +%F)" > "$dst/SOURCE"
fi
cat "$dst/SOURCE"
