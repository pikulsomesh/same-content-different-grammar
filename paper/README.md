# Paper: Same Content, Different Grammar

arXiv preprint draft (named author). A NeurIPS submission is planned later: swap the preamble in
`main.tex` for the official style file with its anonymous option; `sections/` stays unchanged.

## Build

```bash
cd paper && make          # latexmk -pdf; needs TeX Live (latex-extra, bibtex)
make arxiv                # arxiv.tar.gz with sources and main.bbl
```

## Figures and tables

Every figure and generated table comes from the repository, never by hand:

```bash
make figures          # scripts/make_figures.sh: scripts/analyze.py --fake -> figures/*.pdf (simulated placeholders)
make figures-real     # same from results/, once the registered runs are committed
make tables           # scripts/make_tables.py: tables/*.tex from data/bible, typology/data, release/ and the
                      # counterfactual fixtures; rerun when selection.csv, features_coded.csv, covariates.csv,
                      # bible_licenses.csv or data/bible/extra_translations.csv change
```

`figures/source.tex` records whether the figures are simulated (`\simfigstrue`). While they are, every
figure carries a red placeholder tag under it, and a build with `\draftfalse` fails. `figures/SOURCE`
says which commit produced them. Figure files: `fig0_h1b_scale` (Figure 1, H1b headline),
`fig1_learning_curves`, `fig5_counterfactual` (results); `fig2_rankings`, `fig3_tokenizer_agreement`,
`fig4a_scale_un`, `fig4b_scale_opensubtitles` (Appendix I); `fig6_ngram_baseline` (Appendix F).

## NeurIPS checklist

`sections/F_neurips_checklist.tex` holds draft answers to the NeurIPS paper checklist. The arXiv build does not
include it; for the NeurIPS version, `\input` it after the appendices and re-check it against that year's
template. Supporting documents: `release/datasheets/` (one datasheet per corpus) and `release/cards/`.

## Draft markers

| Macro | Meaning |
| --- | --- |
| `\result{...}` (red) | A number or finding to fill from `results/` |
| `\rr` (red ??) | An empty table cell |
| `\tbd{...}` (orange) | A design value not frozen yet |
| `\authornote{...}` (blue) | A decision or check for the author |

Set `\draftfalse` in `main.tex` before posting: the build then fails on any leftover marker.

## References

Every entry in `references.bib` was checked against the paper's arXiv, ACL Anthology or publisher
page on Dec 20, 2026. Corrections to the project brief found in that check:

- Arzt, Hanbury & Blevins (2026): the natural-language analysis uses **68** languages (not "62–68");
  full title adds "Data Shapes Word Order Preferences in Language Models"; still arXiv-only.
- Mayer Martins et al. (ACL 2026): 10 Europarl languages, ~50M-parameter models. "Vocabulary drives
  differences" is the authors' framing; the vocabulary component alone averages R² = 0.65.
- Arnett, Chang & Bergen (2024) byte premium: published at SIGUL 2024 (LREC-COLING workshop).
- Published venues for arXiv items in the brief: White & Cotterell (ACL-IJCNLP 2021), Poelman et al.
  "Confounding Factors..." (EMNLP 2025), Arnett et al. "Tokenizer Inequities" (NeurIPS 2025),
  MultiBLiMP (TACL 2026, 101 languages).
- FLORES-200: cite the NLLB Nature 2024 paper. WALS: v2020.6 (Zenodo, 2026). Concepticon: 3.5.0 (2026).
- Crossmodal-3600's 261,375 captions figure appears only in Google's blog post.
- Cotterell et al. (2018) used 21 Europarl languages and concluded morphology matters;
  Mielke et al. (2019) did not reproduce that with 69 Bible languages.
