# Paper: Same Content, Different Grammar

arXiv preprint draft (named author), plus a NeurIPS-length build of the same sections. Both share
`preamble.tex` (draft markers, figure macros, notation) and every file in `sections/`.

## Structure (January 2027: ACL Rolling Review)

The primary build is `acl.tex`: an ARR long paper in the official ACL style (`acl_style/`, vendored unmodified
from acl-org/acl-style-files, see `acl_style/SOURCE.txt`), anonymous review mode, 8 content pages. Layout and
conventions follow the authors' earlier ARR paper (Figure 1 a schematic, research questions with section
pointers, bold-lead contributions, `Limitations` and `Ethical Considerations` after the conclusion, an appendix
that opens with an overview table and sections that each name the main-text section they continue).
`main.tex` (arXiv, named authors) and `neurips.tex` (NeurIPS-length check) build the same sections.

Main text: `00_abstract`, `01_introduction`, `02_related_work`, `03_setup`, `04_word_order_scale` (RQ1, H1b),
`05_edits` (RQ2, H4/H2b), `06_languages` (RQ3, H1-H3 and the exploratory variance analyses), `07_conclusion`;
then `08_limitations` and `09_ethics` (outside the page limit). The appendix starts with `app_overview` and
`app_verdicts` (the registered-test table and the verbatim verdict paragraphs), then negative results,
additional results and the design, data and reproducibility appendices.

Numbers: every number in the main text is `\AV{key}`, read from `generated/numbers.tex`, which
`make_numbers.py` writes from the analysis build (`make numbers`; `integrate_results.py` calls it). An unknown
key stops a `\draftfalse` build. Figures: `figures.py` draws all eight paper figures in one style
(`style.py`, Atlas palette, 6.3 in wide, 8/9 pt text, bold panel letters) from the same build (`make
paper-figures`; also called by `integrate_results.py`). The exploratory inputs in `figdata/` come from
`scripts/content_share_probe.py --json`, `scripts/translation_fingerprint_probe.py --json` and
`scripts/ranking_stability.py`; rerun them if `results/` changes. Long appendix tables use the `apptable`
environment (longtable in one-column builds, a full-width float in ACL) and wide ones `wtable`.

## Build

```bash
cd paper && make          # latexmk -pdf; needs TeX Live (latex-extra, bibtex)
make check                # fail on undefined references/citations or overfull boxes > 5pt (OVERFULL_PT=...)
make arxiv                # final arXiv bundle, arxiv.tar.gz (refuses drafts and placeholder figures)
make arxiv-draft          # same bundle from the draft, arxiv-draft.tar.gz, for checking only
make neurips              # neurips.pdf: same sections in a NeurIPS layout, statements and checklist after the appendices
make acl                  # acl.pdf, the ARR submission build (needs TEXINPUTS/BSTINPUTS set by the Makefile)
make check-acl            # log checks plus: main text ends by page 8
make check-neurips        # log checks plus: main text (up to \label{maintext:end}) ends by page 9 (MAX_PAGES=...)
```

`neurips.tex` approximates the NeurIPS layout (US letter, 5.5 x 9 inch text, 10pt Times, no paragraph
indent), because the NeurIPS 2027 style file is not released yet and this environment cannot download
earlier ones. When `neurips_2027.sty` is out, drop it into `paper/`, replace the LAYOUT block in
`neurips.tex` with `\usepackage{neurips_2027}` and re-run `make check-neurips`. On Dec 21, 2026, with
results still placeholders, the main text ends on page 8, which leaves about one page for the results
text.

Same toolchain as arXiv (TeX Live 2025) in Docker:
`docker run --rm -v "$PWD":/p -w /p texlive/texlive:TL2025-historic make arxiv-draft`.

CI (`.github/workflows/paper.yml`, job `paper`) runs on changes under `paper/` only: it builds with the
digest-pinned TL2025 image, runs `make check`, builds the arXiv bundle (final when the guards pass,
otherwise the draft bundle) and uploads `main.pdf`, `main.log` and the tarball as an artifact.

### arXiv bundle

`scripts/make_arxiv.py` writes a flattened `main.tex` (all `\input`s expanded, `main.bbl` inlined in place
of `\bibliography`, every comment removed, `\pdfoutput=1` first) plus only the files pdflatex read
according to `main.fls` (generated tables, the figures used, `figures/source.tex`). The `.bib`, unused
figures, review notes, the NeurIPS checklist and scripts never enter it. It checks arXiv's rules
(PDF/PNG/JPEG figures only, no hidden files or build leftovers, safe file names, images under 34
megapixels, sources under 10 MB) and then compiles the bundle alone with pdflatex and no BibTeX, as
arXiv does; the page count must match the local build and no reference may be undefined.

The final bundle is refused while `main.tex` says `\drafttrue`, while `figures/source.tex` says
`\simfigstrue` (simulated placeholder figures), or while `\date` uses `\today` (arXiv rebuilds PDFs,
so the date would drift). Nothing here uploads to arXiv.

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
include it; `neurips.tex` inputs it after the appendices. Re-check it against that year's template. Supporting documents: `release/datasheets/` (one datasheet per corpus) and `release/cards/`.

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

### Citation audit, Dec 21, 2026

All entries (72 after merging PR 62) were re-checked against their landing pages (ACL Anthology, arXiv, publisher, Zenodo,
GitHub), and every citing sentence was checked against the source. No entry was invented. Fixes:

- Metadata: added DOIs (Kallini, Mielke, Cotterell, Mayer Martins), full EACL details for Hirak et al.,
  OpenReview URL for Arnett et al. (NeurIPS 2025), month/address/publisher fixes (White & Cotterell,
  Patil et al., Hasan et al.), and the version-specific Concepticon 3.5.0 DOI (10.5281/zenodo.24555844;
  the concept DOI 7298022 now resolves to 3.5.1). The EMNLP 2026 DOI form without `v1/` (Yang et al.)
  is what the Anthology issues and resolves.
- Claims corrected: Arzt et al. control for resource level, not script (script is handled by an
  alphabetic-only subset); Arnett & Bergen's 22 languages apply only to the morpheme-alignment test;
  Goldfish models are 39M or 125M, not all 125M; Cotterell et al. used n-gram and LSTM models; Kallini
  et al.'s counting rules place verb markers; eBible licenses are Creative Commons or public domain, mostly
  NC/ND, not "permissive"; Shani et al. say "many", not "most"; our tokenizer is byte-level BPE as in GPT-2
  (not SentencePiece byte fallback); Satterthwaite df now cite lmerTest.
- Added 2023–2026 related work: Xu et al. (TACL 2026), Ziv et al. (EACL 2026), Someya et al. (ACL 2025),
  Janarthan et al. (CoNLL 2026), Kuribayashi et al. (ACL 2024), Clark et al. (TACL 2023), Hahn et al.
  (PNAS 2020), Koplenig et al. (Sci. Rep. 2023), Petrov et al. (NeurIPS 2023), Foroutan et al. (ACL 2026),
  BabyBabelLM (EACL 2026), Wang (arXiv 2612.28351).
- The 11 references added by the appendix PR (#62) were also verified; DOIs/URLs added (Chen & Goodman,
  UD, EWT, IMST, BOUN) and FineWeb-2 now cites its COLM 2025 version.
- PARALLEL-10 has no separate publication: Yang et al. (EMNLP 2026) cite it as forthcoming work.

