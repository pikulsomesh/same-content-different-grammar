# docs/

- `index.html`, `assets/`: the static project page, served by GitHub Pages from this folder
  (Settings > Pages > Deploy from a branch > `main` / `/docs`). No build step, no external requests.
- `NEGATIVE_RESULTS.md`: every negative, null, inconclusive and failed result, with sources. Start with `../HANDOFF.md`.
- `DECISIONS.md`: dated decision log. `HANDOFF_CHECKLIST.md`: how to rebuild the handoff package.
- `generated/VERDICTS.md`: every registered verdict, written by `scripts/handoff/verdicts.py`.
- `naturalness.md`, `statistical-review.md`: method notes.
- `exploratory-rankings.md`: exploratory look at why Odia, Indonesian and Persian rank where they do (`scripts/ranking_probe.py`).
- `exploratory-cjk-gap.md`: exploratory look at why the BPE models lose to the char 5-gram on Chinese, Japanese and Korean (`scripts/cjk_gap_probe.py`).
- `exploratory-llama-robustness.md`: the GPT-2 language ranking under a Llama-style architecture (`scripts/llama_robustness.py`).

**Replacing the placeholder figures.** `assets/figures/fig*.svg` are placeholders. When the real figures exist,
export them as SVG or PNG to the same folder, point the `<img>` tags in `index.html` at them, update the alt text
and captions to state the result, and fill the "Result" column of the hypotheses table. Keep `.nojekyll`
so the page is served as is.
