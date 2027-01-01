# docs/

- `index.html`, `grammar.html`, `languages.html`, `scale.html`, `checks.html`, `methods.html`, `assets/`, `data/`: the results
  website, served by GitHub Pages from this folder (Settings > Pages > Deploy from a branch > `main` / `/docs`). Plain HTML, CSS
  and JavaScript, no build step and no external requests. Every number is drawn from `data/results.json`, written by
  `python scripts/site/build_site_data.py` from the latest analysis build; identifying links live only in `assets/config.js`.
  Preview locally with `python3 -m http.server` in this folder.
  (Settings > Pages > Deploy from a branch > `main` / `/docs`). No build step, no external requests.
- `NEGATIVE_RESULTS.md`: every negative, null, inconclusive and failed result, with sources. Start with `../HANDOFF.md`.
- `DECISIONS.md`: dated decision log. `HANDOFF_CHECKLIST.md`: how to rebuild the handoff package.
- `generated/VERDICTS.md`: every registered verdict, written by `scripts/handoff/verdicts.py`.
- `naturalness.md`, `statistical-review.md`: method notes.
- `exploratory-rankings.md`: exploratory look at why Odia, Indonesian and Persian rank where they do (`scripts/ranking_probe.py`).
- `exploratory-cjk-gap.md`: exploratory look at why the BPE models lose to the char 5-gram on Chinese, Japanese and Korean (`scripts/cjk_gap_probe.py`).
- `exploratory-llama-robustness.md`: the GPT-2 language ranking under a Llama-style architecture (`scripts/llama_robustness.py`).

**Updating the website.** Rerun `python scripts/site/build_site_data.py` after a new analysis build (it reads `interim/`
on the `progress` branch, or `--interim DIR`). Charts are drawn in the browser from the data, so there are no figure files to
replace. Colours are set once in `assets/site.css` (`:root`) and match the paper figures. Keep `.nojekyll`.
