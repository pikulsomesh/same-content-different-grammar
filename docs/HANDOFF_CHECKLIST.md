# Handoff checklist: rebuilding the complete package

Run this whenever the results change materially, and once more when every run is in (target 1–3 January 2027).
The goal: the repository, the paper and the handoff zip agree, and a collaborator with only those can take over.
A first package was built on 23 December 2026 from the interim build of 22 December, 20:47 UTC.

## 1. Results are final (or as final as they will get)

- [ ] Every arm in `configs/expected_runs.yaml` is complete, or the missing runs are listed as such in
      `prereg/DEVIATIONS.md` (failed-run rule) and in `docs/NEGATIVE_RESULTS.md` §7.
- [ ] The last `Results:` PR has merged and the Analysis workflow has published a fresh `interim/INTERIM.md` on the
      `progress` branch after it (check the "Generated" line). Dispatch `analysis.yml` by hand if it is stale.
- [ ] `python -m scdg.analysis replicate` has been run with the synthetic arm (prereg §2): Bible verdicts are final
      only where both arms agree.
- [ ] Weights fetched off GitHub before they expire (`scripts/release/fetch_weights.py --download`, first expiry
      21 March 2027), and the Mac Mini and any Colab work directories cleaned up after their results are pushed.

## 2. The register of negative results

- [ ] `python scripts/handoff/verdicts.py` regenerates `docs/generated/VERDICTS.md` (every registered verdict,
      negative ones first).
- [ ] Go through its "Every component not supported" table and update `docs/NEGATIVE_RESULTS.md`: verdicts,
      numbers, the summary table, and §7 (what is still open). Move items that resolved; never delete a negative
      result because a later run made it less interesting.
- [ ] Re-run the exploratory probes whose inputs changed (`scripts/*_probe.py`, `scripts/cf_per_verse_cost.py`) and
      update §3. `scripts/scale_ranking_probe.py` needs the complete OpenSubtitles and UN 5 MB arms.
- [ ] Change the "**As of:**" line of `docs/NEGATIVE_RESULTS.md` to the new analysis stamp (the bundle script checks
      that it matches).
- [ ] `python scripts/site/build_site_data.py` refreshes the results website's data (`docs/data/`) from the same
      build; open `docs/index.html` through `python3 -m http.server` in `docs/` to check it.
- [ ] Add new decisions to `docs/DECISIONS.md`; update "Where the study stands" and "What is running" in `HANDOFF.md`.

## 3. The paper

- [ ] `paper-results.yml` has regenerated `paper/generated/` from the final build (or run `make results` in `paper/`).
- [ ] `paper/sections/app_negative.tex` matches `docs/NEGATIVE_RESULTS.md` (same verdicts and numbers; drop the
      daggers once an arm is complete).
- [ ] Every `\result`, `\tbd`, `\rr` and `\authornote` is filled; simulated figures replaced; fixed date set;
      `\draftfalse`. Then `make check`, `make check-neurips` (9 pages) and `make arxiv` succeed.
- [ ] Launch drafts (blog post, social thread, talk deck) refreshed from the final verdicts, or marked as drafts.

## 4. Material outside git

Keep it in one folder (the project's shared folder used `/mnt/project-files/handoff/outside/`), laid out as:

- `artifacts/`: fresh exports of every document kept outside git (arXiv submission package, linguist review
  packet, pre-registration draft, launch post, talk deck). Export each again; edits made since the last export are
  otherwise lost.
- `working-notes/`: the analysis and paper notes written outside the repository.
- `project-notes/PROJECT_NOTES.md`: operational notes (commands, run ids, quirks); refresh from the project's notes,
  leaving out anything personal.
- `brief/`: the original brief. `workstreams.md`: every workstream and its outcome; add new ones.

## 5. Build and check

```bash
sudo apt-get install latexmk texlive-latex-extra texlive-fonts-recommended texlive-science lmodern   # once
python scripts/handoff/build_bundle.py --check                       # stamps and paths; fails if stale
python scripts/handoff/build_bundle.py --outside /path/to/outside    # drafts
python scripts/handoff/build_bundle.py --outside /path/to/outside --final   # camera-ready arXiv source
```

- [ ] Open the zip on a clean machine: README → HANDOFF → NEGATIVE_RESULTS → VERDICTS → papers. Every link resolves,
      every PDF opens, nothing in it is training text, weights or the synthetic corpus.
- [ ] Clone the repository fresh and run `pytest -q` and `python scripts/reproduce.py --smoke`.
- [ ] Share the zip with the collaborator separately from the repository.
