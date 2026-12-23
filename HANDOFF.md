# Handoff: start here

This page is for a collaborator or co-author who is taking over or joining the study with no other context. With
this repository and the handoff bundle (a zip of the papers, outside documents and working notes; see
[What is outside the repository](#what-is-outside-the-repository)), you should be able to see everything that was
decided, everything that worked and did not, what is still running, and how to carry on.

**State as of 23 December 2026.** Training is about half done, the pre-registration is frozen, one gate check has
failed, and the paper is a complete draft with interim results. The hard deadline for all runs and the paper is
**3 January 2027**.

## Read in this order

1. [`README.md`](README.md): the question, the design and how to reproduce.
2. [`prereg/PREREGISTRATION.md`](prereg/PREREGISTRATION.md) (frozen at tag `prereg-v1`) and
   [`prereg/DEVIATIONS.md`](prereg/DEVIATIONS.md) (every later change, dated, with whether results had been seen).
3. [`docs/NEGATIVE_RESULTS.md`](docs/NEGATIVE_RESULTS.md): every negative, null, failed or abandoned result, and
   [`docs/generated/VERDICTS.md`](docs/generated/VERDICTS.md), every registered verdict, generated.
4. [`docs/DECISIONS.md`](docs/DECISIONS.md): who decided what, when, and why.
5. The live interim analysis: `interim/INTERIM.md` on the
   [`progress` branch](https://github.com/pikulsomesh/same-content-different-grammar/blob/progress/interim/INTERIM.md),
   rebuilt from `results/` after each results merge, and the run board `results/PROGRESS.md` on the same branch.
6. The paper: `paper/` (LaTeX; `make` builds `main.pdf`, the arXiv version; `make neurips` the 9-page NeurIPS
   layout). Built PDFs are in the handoff bundle.

## Where the study stands

| Test | What it asks | Verdict at the last interim (22 Dec, 20:47 UTC) |
|---|---|---|
| G1a | Bible rankings stable across seeds | incomplete (bytes) |
| G2 | UN rankings at 5 MB match 500 MB | not testable yet (no 500 MB run finished) |
| **G3** | Translation noise small relative to language | **failed** (0.405 vs 0.20; final) |
| H1 | SOV vs SVO within 5% | inconclusive, low-powered |
| H1b | Verb-final English within 5% at 5/50/500 MB (the headline) | not run yet |
| H2 | Agglutinative vs fusional within 5% (bytes) | inconclusive, low-powered |
| H2b | Fusionalized Turkish within 5% | supported (cost small but nonzero) |
| H3 | Writing system beats each grammar block | inconclusive |
| H4 | A single edit changes speed but not endpoint | inconclusive (0 of 5) |

Because G3 failed, the registered plan requires the 50-language **synthetic corpus**, and every Bible-arm verdict
stays provisional until the synthetic arm agrees in direction (prereg §2; `python -m scdg.analysis replicate`).
The paper was reframed around this: confirmatory verdicts first, then the exploratory finding that content and
translation, not language, dominate the Bible numbers (`docs/exploratory-content-share.md`,
`docs/exploratory-translation-fingerprint.md`).

Run completeness (interim): Bible 219/300; English edits 41/75; Hindi edits 0/50; Turkish H2b 21/30; G3 extra
translations 24/24; n-gram baselines and Llama robustness complete; UN 5 MB 9/18; UN 50 MB and 500 MB 0; H1b and
positive control 0/54; OpenSubtitles 22/60; synthetic 0/455 (corpus being generated). `configs/expected_runs.yaml`
lists every registered run; `python scripts/interim.py` reports what is in.

## What is running and what comes next

| Work | Where | State and next step |
|---|---|---|
| Bible arm (BPE done, bytes finishing), English/Hindi/Turkish edits | GitHub-hosted runners via `train-matrix.yml` | Results arrive through `collect-results.yml`, which opens auto-merging `Results:` PRs |
| UN 500 MB identity + verb-final (H1b), seed 0 | Hosted runners, chained ~6 h hops (about 34 h per run) | Restarted after an out-of-memory failure (PR 152); chains automatically |
| UN 5/50 MB six languages, H1b core, positive control, parse noise | Hosted runners | To re-dispatch once the Bible byte arm is done (`train-matrix.yml` with arm `un-5mb`/`un-50mb`, `configs/scale.yaml`; see the example below) |
| OpenSubtitles 5 MB / 15 MB, then the 40M capacity arm | Mac Mini self-hosted runners (`mac-queue.yml`, `configs/mac_queue.toml`) | Queued; the Mac Mini is available to the project through about 1 January |
| Synthetic corpus | Google Colab (`notebooks/synth_corpus_colab.ipynb`, Gemma 4 26B-A4B on vLLM) | Generating to the owner's Google Drive; then uploaded as release `synth-corpus-v1` (`docs/synthetic-handoff.md`) |
| Synthetic arm training (300 runs + 155 edit runs) | Hosted runners (arms `synth`, `synth-cf`) | Starts once the release asset exists; open PR 210 would let a whole arm train on a Colab GPU instead |
| Paper results | `paper-results.yml` after each Analysis build | Regenerates `paper/generated/` (verdict paragraphs, macros); never type numbers into section files |

Example dispatch (restarting the UN 500 MB chain by hand if automatic chaining fails):

```bash
gh api -X POST repos/pikulsomesh/same-content-different-grammar/actions/workflows/train-matrix.yml/dispatches \
  -f ref=main -f inputs[arm]=un-500mb -f inputs[langs]=eng-cf-identity,eng-cf-xov -f inputs[tokenizers]=bpe \
  -f inputs[seeds]=0 -f inputs[config]=configs/scale-500mb.yaml -f inputs[data_root]=data/processed/un/un-500mb \
  -f "inputs[data_build]=bash data/un/build_un_hosted.sh <un-counterfactual run id>" \
  -f "inputs[data_key_files]=data/un/**,data/nway/layout_arms.py" -f inputs[max_parallel]=2 \
  -f inputs[resume_from_run]=<last run id>
```

Open pull requests at handoff: **#210** (train on CUDA, Colab arm runner), **#166** (exploratory ranking
stability; text already used in the paper, not merged), and bot `Results:` PRs that merge themselves.

## Rules the code and paper depend on

- **Pre-registration.** Never edit `prereg/PREREGISTRATION.md`; log every change in `prereg/DEVIATIONS.md`,
  saying whether results had been seen. The trainer refuses the test split for runs that do not descend from
  `prereg-v1`. Pilots use `--eval-split dev`.
- **One recipe per arm.** The loader refuses an arm whose runs differ in config, trainer step or hardware; do not
  mix MLX and torch, padded and length-grouped steps, or CPU and GPU within an arm.
- **Paper numbers come from scripts.** Results in the paper come from `paper/generated/` (written by
  `paper/scripts/integrate_results.py` from the interim build) and from `paper/scenarios/`, which holds a
  pre-written paragraph for every reachable verdict. Copy the paragraph that matches the verdict; do not edit one
  to fit another.
- **Anonymity.** Use `\coderepo` and `\preregcommit` in paper text, never the repository URL or a commit hash;
  `scripts/release/anonymize.py` builds the NeurIPS mirror.
- **Weights and data licences.** Training text is never redistributed. Weights only where the source licence
  allows (`release/bible_licenses.csv`, `scripts/launch/weights_allowed.py`); OpenSubtitles and n-gram arms are
  metrics only. Claude output never enters training data or the released corpus (`CONTRIBUTING.md`).
- **Words.** Say "content-parallel", not "content-identical"; "equivalent within 5%", never "no cost"; H1b is
  "verb-final in an otherwise head-initial grammar".

## What only the authors can do

- Upload the synthetic corpus tarballs from Google Drive to the GitHub release `synth-corpus-v1`
  (`docs/synthetic-handoff.md`); automated sessions cannot create releases.
- Run `scripts/release/fetch_weights.py --download` on a machine that can reach GitHub's artifact storage before
  the first weights expire on **21 March 2027**.
- Hugging Face: provide a token and namespace, and approve the first (private) upload.
- Confirm the Finnish and Korean licence overrides and identify the Zulu edition (`release/CHECKLIST.md`).
- arXiv: co-author consent, read the full PDF, open the PARALLEL-10 OSF page (https://osf.io/qdw42/overview), pick
  the posting date. The arXiv package notes are in the handoff bundle.
- Re-enable or keep the Mac Mini runners; credentials for Colab, Drive, AWS Bedrock or NVIDIA stay with the owner.

## Where everything lives

| Path | What it holds |
|---|---|
| `src/scdg/` | Package: trainer (`train.py`, torch and MLX backends), tokenizers, counterfactual transforms (`counterfactual/`), analysis (`analysis/`, R models in `confirmatory.R`), synthetic generation (`synth/`), release tools |
| `configs/` | Frozen recipes (`bible.yaml`, `scale*.yaml`), `expected_runs.yaml` (every registered run), synthetic configs |
| `data/` | Build scripts and manifests for Bible, UN, OpenSubtitles, evaluation and synthetic data; processed text is git-ignored and rebuilt |
| `counterfactual/` | Transform specifications, parser checks, RQ4 rule |
| `typology/` | Feature tables, sources and coding decisions |
| `results/<arm>/<lang>/<tokenizer>/seed<k>/` | Every finished run: `meta.json`, `curve.jsonl`, `verse_bits.tsv` |
| `scripts/` | `analyze.py`, `interim.py`, `reproduce.py`, launch helpers, exploratory probes (`*_probe.py`), `run_qc.py`, `independent_check.py` |
| `docs/` | Project page, method notes, every exploratory analysis, synthetic plan, this study's negative results and decisions |
| `paper/` | LaTeX, generated results, figures, `scenarios/`, internal reviews (`REVIEW*.md`), claims audit (`AUDIT.md`), positioning and scoop check |
| `release/` | Licences, checklist, model and data cards, anonymous mirror |
| `.github/workflows/` | `train-matrix` (all training), `collect-results`, `progress` (interim + run board), `analysis`, `paper`, `paper-results`, data builds (`un-data`, `opensubs-data`, `un-counterfactual`), `mac-queue`, checks |

Branches: `main` (protected; PRs need the `test` check and auto-merge); `progress` (bot-written interim pages);
`results/*` (bot); `claude/*` (working branches). Tag: `prereg-v1` (commit `3c66f094`).

## Rebuilding the package

[`docs/HANDOFF_CHECKLIST.md`](docs/HANDOFF_CHECKLIST.md) lists the steps to refresh everything when results change,
and once more when every run is in. `python scripts/handoff/verdicts.py` regenerates
[`docs/generated/VERDICTS.md`](docs/generated/VERDICTS.md) (every registered verdict from the latest analysis build),
and `python scripts/handoff/build_bundle.py --outside <folder>` checks that the negative-results register matches that
build, builds the papers and writes the zip.

## What is outside the repository

The handoff bundle (`scdg-handoff-<date>.zip`, shared separately) holds what is not in git:

- `papers/`: built PDFs of the arXiv and NeurIPS-layout drafts from the commit named in its README.
- `artifacts/`: exports of documents kept outside git: the original pre-registration draft, the arXiv submission
  package, the linguist review packet, the launch post and social thread, and the talk deck.
- `working-notes/`: analysis notes, review rounds, the claims audit, stress test and reframe proposal written
  during the project.
- `project-notes/`: the running project notes (decisions, compute plan, quirks) kept by the agents that did the
  work, one file per subject.
- `interim/`: a snapshot of the interim analysis and its figures.
- `brief/`: the original project brief.
- `workstreams.md`: every workstream that ran, with its outcome.
