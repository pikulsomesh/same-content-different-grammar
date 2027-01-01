# Same Content, Different Grammar

Paper: **Content Outweighs Grammar in 50-Language Small-Model Training** (ACL Rolling Review submission; build `paper/acl.tex`).

**Which human languages do small language models learn fastest when the content is held fixed?**

Language models are often said to find some languages harder than others. Recent work reports, for example,
that subject–object–verb (SOV) languages get about 10% harder than subject–verb–object (SVO) ones as training
data grows. In those comparisons, though, languages differ in how much text they have, what it says and how good
it is, so grammar and data are tangled together. This study holds the content fixed and changes only the language,
or only one feature of its grammar, and measures how many bits a model needs to encode the same held-out text.

<!-- anon:remove -->
## Everything in one place

| What | Where |
| --- | --- |
| Paper, ACL ARR submission (PDF) | [`paper/pdf/scdg-acl-arr.pdf`](paper/pdf/scdg-acl-arr.pdf) |
| Paper, arXiv version (PDF) | [`paper/pdf/scdg-arxiv.pdf`](paper/pdf/scdg-arxiv.pdf) |
| Paper, NeurIPS layout (PDF) | [`paper/pdf/scdg-neurips-layout.pdf`](paper/pdf/scdg-neurips-layout.pdf) |
| Start-here guide | [`HANDOFF.md`](HANDOFF.md) |
| Handoff bundle (papers, arXiv source, outside notes) | [`handoff/scdg-handoff-2027-01-01.zip`](handoff/scdg-handoff-2027-01-01.zip) |
| Collaborator package (run manifest, open-licence Bible text, handoff) | [`handoff/scdg-collaborator-2027-01-01.zip`](handoff/scdg-collaborator-2027-01-01.zip) |
| Trained weights, one zip per arm and language (490 models) | release [`weights-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/weights-v1) |
| UN training text (the one redistributed training text) | release [`data-un-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/data-un-v1) |
| Every GitHub Actions run and job log | release [`run-logs-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/run-logs-v1) |
| Per-run results (metrics, curves, per-verse bits) | [`results/`](results/) |

<!-- anon:end -->

<!-- anon:remove -->
- **Project page:** <https://pikulsomesh.github.io/same-content-different-grammar/> (built from [`docs/`](docs/))
<!-- anon:end -->
- **Pre-registration:** [`prereg/PREREGISTRATION.md`](prereg/PREREGISTRATION.md), with every later change dated in [`prereg/DEVIATIONS.md`](prereg/DEVIATIONS.md)
<!-- anon:remove -->
- **Run progress:** [`results/PROGRESS.md` on the `progress` branch](https://github.com/pikulsomesh/same-content-different-grammar/blob/progress/results/PROGRESS.md), rebuilt hourly
- **Paper:** arXiv preprint in preparation (LaTeX source in [`paper/`](paper/)); see [Citation](#citation)
<!-- anon:end -->

> **Status (23 December 2026):** training is about half done. One registered gate check has failed: translation
> noise is too large relative to language differences (G3), so the registered synthetic corpus is being generated
> and every Bible-arm verdict is provisional until it replicates. Result slots on this page are placeholders until
> the pre-registered analysis has run on the final runs; interim results are on the run progress page.

- **New to the project?** Start with [`HANDOFF.md`](HANDOFF.md). Every negative, null, inconclusive or failed
  result is listed in [`docs/NEGATIVE_RESULTS.md`](docs/NEGATIVE_RESULTS.md), and every decision in
  [`docs/DECISIONS.md`](docs/DECISIONS.md).

## What the study asks

| | Question | Status in the pre-registration |
| --- | --- | --- |
| RQ1 | With content fixed, do monolingual models learn some languages faster or better than others? | Descriptive |
| RQ2 | Which layers of grammar (word order, morphology, writing system, pragmatics) explain the differences? | Confirmatory: H1, H2, H3 |
| RQ3 | If one grammatical feature of the same corpus changes and nothing else, how much does learning change? | Confirmatory: H1b, H2b, H4 |
| RQ4 | Does an engineered language variant or a structured representation beat every natural language? | Exploratory |

The registered hypotheses, in short (exact tests, margins and models are in the pre-registration):

- **H1.** Dominant word order (SOV versus SVO) does not change final surprisal by 5% or more, after adjusting for the writing system.
- **H1b.** Reordering English to SOV changes final surprisal by less than 5% at every data size up to 500 MB (scale counterfactual on UN text).
- **H2.** With byte-level input, agglutinative and fusional languages differ by less than 5%.
- **H2b.** Merging Turkish suffix sequences into portmanteau forms changes final surprisal by less than 5%.
- **H3.** The writing system explains more variance than any grammatical layer.
- **H4.** At least one information-preserving single-feature edit leaves the endpoint within 5% but changes learning speed.

A decision gate (checks G1–G3: seed stability, scale stability, translation noise) decides whether a synthetic,
content-identical corpus is generated as a second phase.

## Design at a glance

Every model is a small GPT-2-style decoder (about 1.5 million parameters in the Bible arm and 12.5 million in the scale arm) trained from scratch on one language,
with one frozen recipe per arm. The primary metric is **verse surprisal**: the total bits a model needs to encode
a held-out unit of text. Because the held-out text says the same thing in every language, bits are comparable
across languages and tokenizers. Each language is trained with a per-language BPE tokenizer and with raw bytes,
3 seeds each (5 for the counterfactual arm).

| Arm | Languages | Data | Role |
| --- | --- | --- | --- |
| **Bible** | 50 (49 natural languages in 17 families enter the confirmatory tests; Esperanto is kept for RQ4) | New Testament, one human translation per language, verse-aligned, about 1 MB each | Confirmatory for H1–H3; gate checks G1, G3 |
| **Bible counterfactual** | English and Hindi bases, about 12 variants, plus Turkish for H2b | The same text with one feature changed (core word order, adposition and relative-clause order, artificial gender, case marking, script, fusional morphology), against a parse-and-relinearize identity control | Confirmatory for H2b, H4 |
| **UN scale** | Arabic, Chinese, English, French, Russian, Spanish | UN Parallel Corpus, six-way aligned, 5 / 50 / 500 MB | Gate check G2 |
| **UN scale counterfactual** | English: identity, SOV, consistently head-final, local-shuffle positive control | The same UN English slices | Confirmatory for H1b |
| **OpenSubtitles** | The six UN languages plus Turkish, Persian, Hungarian, Finnish | English-pivot 10-way subtitle set, 5 MB and 15 MB | Secondary check beside G2, never pooled with UN |
| **Baselines and robustness** | Subsets | Byte 5-gram Kneser–Ney baseline; Llama-style decoder on 12 languages | Registered secondary / exploratory |
| **Synthetic** (only if the gate calls for it) | 20 or 50 | Generated from content specifications | Confirmatory replication |

Hardware: GitHub-hosted runners for the Bible, counterfactual, UN and H1b runs (Bible-scale runs take minutes
each) and one Apple-silicon Mac Mini for the OpenSubtitles and capacity arms. Total cash budget is about $100.

## Results

*Placeholder.* Figures and tables appear here and on the project page once the registered analysis has run on
the final runs. Until then, see the [run progress page](https://github.com/pikulsomesh/same-content-different-grammar/blob/progress/results/PROGRESS.md).

| Figure | Shows | Status |
| --- | --- | --- |
| 1 | SOV effect on UN English at 5, 50 and 500 MB, with intervals (H1b) | pending |
| 2 | Single-feature edits on the Bible: effect on endpoint and on learning speed (H2b, H4) | pending |
| 3 | 50-language Bible backdrop: bits per verse by language, BPE and bytes (H1–H3) | pending |
| 4 | Decision gate G1–G3 | pending |

## Reproduce

Requires Python 3.10+. From a fresh clone:

```bash
pip install -e ".[dev,torch,analysis]"      # or ".[dev,mlx,analysis]" on Apple silicon
pytest -q
python scripts/reproduce.py --smoke   # about a minute: toy corpus -> train -> release staging -> anonymous mirror
```

Every stage skips work that is already done, so a command can be re-run after an interruption, and `--print`
shows the commands without running them.

The registered mixed models run in R, and the paper needs TeX. Without R, `analyze.py` still runs and reports the
models as skipped. On Ubuntu 24.04:

```bash
sudo apt-get install r-base-core r-cran-lme4 r-cran-lmertest r-cran-jsonlite         # registered models
sudo apt-get install latexmk texlive-latex-extra texlive-fonts-recommended lmodern  # paper
```

What a fresh clone can rebuild:

- **Bible data and the n-gram baselines** need only GitHub. They rebuild exactly: the text matches the line and
  byte counts recorded by the committed Bible runs, and re-scored baselines match their `verse_bits.tsv`.
- **Counterfactual parsing** also downloads Stanza models from Hugging Face; **UN** and **OpenSubtitles** download
  from the UN corpus site and OPUS.
- **Analysis and paper** need no downloads: they start from the committed `results/`.

### Bible arm (50 languages)

```bash
python scripts/reproduce.py --arm bible                 # data -> 50 languages x 2 tokenizers x 3 seeds -> figures -> release dry run
python scripts/reproduce.py --arm bible --langs eng tur --seeds 0   # a subset
```

This is about 300 CPU-hours run one after another. The [`train-matrix.yml`](.github/workflows/train-matrix.yml)
workflow runs the same commands in parallel on GitHub runners. Data details: [`data/bible/README.md`](data/bible/README.md).

### Bible counterfactual arm

```bash
pip install -e ".[counterfactual]"     # the pinned Stanza parser
python -m scdg.counterfactual.parse --lang eng --src data/processed/bible/eng --out data/processed/conllu/bible/eng
python -m scdg.counterfactual.build --lang eng --src data/processed/bible/eng \
    --parsed data/processed/conllu/bible/eng --out-root data/processed/bible
python -m scdg.train --config configs/bible.yaml --data data/processed/bible/eng-cf-sov --lang eng-cf-sov \
    --tokenizer bpe --seed 0 --out results/bible-cf/eng-cf-sov/bpe/seed0
```

Repeat for Hindi (`--lang hin`). The control for every variant is `<lang>-cf-identity`, not the raw text. See
[`counterfactual/README.md`](counterfactual/README.md) for the variant list and the parser check.

### UN scale arm and its counterfactual

```bash
data/un/download_un6way.sh                    # about 4 GB download
python data/un/prepare_un_slices.py --src data/raw/un
scripts/launch/build_un_cf.sh                 # parse UN English, build identity / SOV / head-final / local-shuffle
python data/nway/layout_arms.py --slices data/processed/un --out data/processed/un \
    --arm un-5mb=train_5MB --arm un-50mb=train_50MB --arm un-500mb=train_500MB
```

Train with `configs/scale.yaml`. Details: [`data/un/README.md`](data/un/README.md).

### OpenSubtitles set

```bash
data/nway/build_opensubs.sh                   # needs about 12 GB free and access to OPUS
```

Details: [`data/nway/README.md`](data/nway/README.md).

### Analysis and figures

```bash
python scripts/analyze.py                          # gate, registered mixed models (R: lme4, lmerTest), figures, report
python scripts/analyze.py --fake                   # the same pipeline on simulated runs, for testing only
python scripts/reproduce.py --from-results DIR     # rebuild the figures from the released results dataset
```

`build/analysis/report.md` is the report. On the full data the registered models take over half an hour.

### Paper

```bash
cd paper && make && make check             # main.pdf
make check-neurips                         # NeurIPS-length build and page limit
```

<!-- anon:remove -->
Details, including the generated tables and figures: [`paper/README.md`](paper/README.md).
<!-- anon:end -->

## Data, licenses and what is released

| What | Where | License |
| --- | --- | --- |
| Code | This repository | MIT |
| Metrics: learning curves, per-verse bits, run records | Hugging Face dataset (link added at release) | CC BY 4.0 (numbers and standard verse references only, no source text) |
| Model weights and tokenizers | GitHub release [`weights-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/weights-v1), one zip per arm and language | Follows the training text, see below |
| Training text | **Not redistributed**, except the UN slices (GitHub release [`data-un-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/data-un-v1), UN terms allow it with acknowledgement). Scripts rebuild every text from its source at a pinned version | The source's own license |

**Weights follow the license of the text they were trained on.** Public-domain, CC BY or attribution-only text
gives CC BY 4.0 weights; CC BY-SA text gives CC BY-SA 4.0 weights; NoDerivatives, NonCommercial or unlicensed text
gives metrics only (the runs stay fully reproducible from the scripts). For the Bible arm that means weights for
37 of 50 languages and metrics only for 13.

| Source | Terms | Weights |
| --- | --- | --- |
| [eBible corpus](https://github.com/BibleNLP/ebible) (43 languages) and the Christodoulopoulos & Steedman (2015) Bible corpus (7) | Per translation; see [`release/bible_licenses.csv`](release/bible_licenses.csv) | Per translation |
| [UN Parallel Corpus v1.0](https://www.un.org/dgacm/en/content/uncorpus) | Free to use; acknowledge the United Nations; cite Ziemski et al. (2016) | CC BY 4.0 |
| [OpenSubtitles2018](https://opus.nlpl.eu/) via OPUS | No explicit license | Metrics only |
| Evaluation sets (FLORES+, Belebele and others) | Each set's own license | Not trained on |

Full per-source notes, attribution text and the release checklist: [`release/LICENSES.md`](release/LICENSES.md)
and [`release/README.md`](release/README.md). Datasheets: [`release/datasheets/`](release/datasheets/).

## Repository layout

| Path | What lives there |
| --- | --- |
| `src/scdg/` | Python package: models (PyTorch and MLX), tokenizers, training loop, evaluation, counterfactual transforms, analysis |
| `configs/` | Frozen run recipes, one YAML per arm, and the list of expected runs |
| `data/` | Data scripts and small committed metadata (language selection, splits). Raw corpora are never committed |
| `prereg/` | Pre-registration and the dated deviations log |
| `typology/` | WALS, Grambank and URIEL feature tables for the sample |
| `counterfactual/` | Design notes for the single-feature transforms and RQ4 |
| `scripts/` | Command-line entry points (`reproduce.py`, `analyze.py`, `progress.py`, ...) |
| `results/` | Per-run metrics (small JSON and TSV only); every figure rebuilds from here |
| `release/` | Licenses, datasheets, model-card templates, upload and anonymization scripts |
<!-- anon:remove -->
| `paper/` | LaTeX source of the preprint |
<!-- anon:end -->
<!-- anon:remove -->
| `docs/` | Project page (GitHub Pages) and method notes |
<!-- anon:end -->
| `tests/` | Unit tests and the CI smoke run |

### Architectures

`model.arch` in a config picks the decoder; both exist in MLX and PyTorch with matching parameter names.

- `gpt2` (main, every arm): pre-LayerNorm, GELU MLP, learned absolute positions, tied embeddings.
- `llama` (robustness): RMSNorm, SwiGLU, rotary position embeddings, no biases, tied embeddings, and the same
  width, depth, heads and parameter count outside the embeddings. `configs/robustness_llama.yaml` extends the
  frozen Bible recipe; its 12 languages are in `data/bible/robustness12.csv`.

## Terms used

- **BPE (byte-pair encoding):** a subword tokenizer that merges frequent symbol pairs, trained per language (4,096 tokens for the Bible arm).
- **Byte-level tokenizer:** the 256 raw UTF-8 bytes as the vocabulary.
- **Verse surprisal:** total bits a model needs to encode one held-out verse (or aligned unit). Comparable across languages and tokenizers because the content is the same.
- **Identity control:** the base text parsed and rewritten in its original order by the same code path as a counterfactual variant, so pipeline artifacts affect both sides equally.
- **MLX:** Apple's array framework for machine learning on Apple silicon.

<!-- anon:remove -->
## Citation

The preprint is not on arXiv yet. Until it is, please cite the repository:

```bibtex
@misc{mohapatra2026scdg,
  title        = {Content Outweighs Grammar in 50-Language Small-Model Training},
  author       = {Mohapatra, Somesh},
  year         = {2026},
  howpublished = {\url{https://github.com/pikulsomesh/same-content-different-grammar}},
  note         = {arXiv identifier to be added}
}
```

<!-- anon:end -->
## Contributing and license

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Code is MIT-licensed ([`LICENSE`](LICENSE)); data licenses follow each
source ([`release/LICENSES.md`](release/LICENSES.md)).
