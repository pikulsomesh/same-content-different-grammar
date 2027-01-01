# Handoff: start here

This page is for a collaborator or co-author who is taking over or joining the study with no other context. With
this repository and the handoff bundle (a zip of the papers, outside documents and working notes; see
[What is outside the repository](#what-is-outside-the-repository)), you should be able to see everything that was
decided, everything that worked and did not, what is still running, and how to carry on.

**State as of 1 January 2027.** Every arm that was run is complete (UN 500 MB with one seed). The pre-registration
is frozen, the translation-noise gate (G3) failed, the synthetic corpus it calls for was stopped unfinished and never
trained on, and the paper is final: the ACL ARR submission [`paper/pdf/scdg-acl-arr.pdf`](paper/pdf/scdg-acl-arr.pdf)
and the arXiv version [`paper/pdf/scdg-arxiv.pdf`](paper/pdf/scdg-arxiv.pdf). Weights, UN text and job logs are the
releases [`weights-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/weights-v1), [`data-un-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/data-un-v1) and
[`run-logs-v1`](https://github.com/pikulsomesh/same-content-different-grammar/releases/tag/run-logs-v1); the handoff and collaborator zips are in [`handoff/`](handoff/).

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
6. The paper: `paper/` (LaTeX; `make acl` builds the ACL ARR submission, `make` the arXiv version `main.pdf`,
   `make neurips` the NeurIPS layout). Built PDFs are in [`paper/pdf/`](paper/pdf/).

## Where the study stands

| Test | What it asks | Verdict (final build, 1 Jan 2027 17:03 UTC, 842 runs) |
|---|---|---|
| G1a | Bible rankings stable across seeds | passed (0.990) |
| G2 | UN rankings at 5 MB match 500 MB | **failed, provisional** (ρ 0.771, one seed at 500 MB; French and Mandarin swap, 0.017 bits apart); 50 vs 500 MB identical; OpenSubtitles secondary ρ 0.988 |
| **G3** | Translation noise small relative to language | **failed** (0.405 vs 0.20) |
| H1 | SOV vs SVO within 5% | inconclusive, low-powered |
| H1b | Verb-final English within 5% at 5/50/500 MB (the headline) | supported: +3.1% / +4.1% / +4.0% (500 MB one seed), above zero, slope slightly positive; **the parse-noise control costs as much** (5/50 MB) |
| H2 | Agglutinative vs fusional within 5% (bytes) | inconclusive, low-powered |
| H2b | Fusionalized Turkish within 5% | supported (+1.1% BPE, +2.9% bytes); flexive secondary refuted under bytes |
| H3 | Writing system beats each grammar block | inconclusive |
| H4 | A single edit changes speed but not endpoint | refuted (0 of 7; every edit costs 0.6–3.1%, none changes speed) |

Because G3 failed, the registered plan requires the 50-language **synthetic corpus**. Generation stopped at 42,076
documents when Colab units ran out (23 Dec), and no synthetic model was trained, so every Bible-arm verdict stays
provisional (prereg §2). The paper leads with the causal edits, reports that their costs match parse-noise
controls, and treats the 50-language arm as a descriptive backdrop dominated by content and translation.

Run completeness: every arm that was run is complete, including UN 500 MB seed 0 (12 of 12, finished 1 Jan 2027).
UN 500 MB seeds 1–2 and the synthetic arms (455 runs) were not run.
`configs/expected_runs.yaml` lists every registered run; `results/PROGRESS.md` on the `progress` branch shows them.

## What is running and what comes next

| Work | Where | State and next step |
|---|---|---|
| Paper | `paper/` | Final, generated from the 1 Jan build. Primary: ACL ARR submission `acl.tex` (`make acl`, `make check-acl`, 8 pages; PR 342); the arXiv version `main.tex` (`make arxiv`) and the NeurIPS layout still build |
| Synthetic corpus | Owner's Google Drive (`MyDrive/scdg-synth/phase2-full`, 42,076 docs) | Paused; finish when Colab units renew (or about $15 on Bedrock), then release `synth-corpus-v1` and train arms `synth`/`synth-cf` (`docs/synthetic-handoff.md`) |
| Weights | GitHub Actions artifacts | Fetch before they expire (first 21 March 2027): `scripts/release/fetch_weights.py --download` |
| Mac Mini | Self-hosted runners | Idle; all arms done. `~/Downloads/scdg-collaborator-mac.zip` holds the fetched weights (484 models) and UN text for the collaborator package |

Example dispatch (restarting the UN 500 MB chain by hand if automatic chaining fails):

```bash
gh api -X POST repos/pikulsomesh/same-content-different-grammar/actions/workflows/train-matrix.yml/dispatches \
  -f ref=main -f inputs[arm]=un-500mb -f inputs[langs]=eng-cf-identity,eng-cf-xov -f inputs[tokenizers]=bpe \
  -f inputs[seeds]=0 -f inputs[config]=configs/scale-500mb.yaml -f inputs[data_root]=data/processed/un/un-500mb \
  -f "inputs[data_build]=bash data/un/build_un_hosted.sh <un-counterfactual run id>" \
  -f "inputs[data_key_files]=data/un/**,data/nway/layout_arms.py" -f inputs[max_parallel]=2 \
  -f inputs[resume_from_run]=<last run id>
```

Open pull requests at handoff: **#325** (final paper text, this package; #210, CUDA training, merged), **#166** (exploratory ranking stability; text already in the paper, not merged), bot `Results:` PRs that merge
themselves, and a stale bot PR **#287** (opened 25 Dec, not merged; check whether its runs are already on `main`).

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
- **Weights and data licences.** Training text is never redistributed, except the UN slices (release `data-un-v1`, with the UN acknowledgement; owner's decision, 1 Jan 2027). Weights (release `weights-v1`) only where the source licence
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
| `logs/mac-mini/` | Job index and logs from the Mac Mini runners |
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

The handoff bundle ([`handoff/scdg-handoff-2027-01-01.zip`](handoff/scdg-handoff-2027-01-01.zip), also committed here) holds what is not otherwise in git:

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
