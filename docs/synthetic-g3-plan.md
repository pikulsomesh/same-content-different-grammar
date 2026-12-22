# If G3 fails: the synthetic phase, costed (Dec 22, 2026)

Planning note, written before the gate is decided. Nothing here generates paid data or launches training.
The gate itself is computed once by `scripts/analyze.py` when all its inputs exist (prereg-v1 §6) and its
output is accepted as is; this note only prepares for one outcome.

## 1. Where G3 stands now

`python scripts/g3_projection.py` (new) runs the registered `gates.g3` on the committed runs and adds one bound:
the share if every G3 language still missing scored exactly like its main translation.

| language | seeds | extra − main (mean log2 bits) |
|---|---|---|
| eng (engwebp vs engfbv) | 3 | −0.123 |
| hin (hin2017 vs hincv) | 3 | −0.061 |
| spa (spaRV1909 vs spapddpt) | 3 | +0.041 |
| tam (tam2017 vs tamtcv) | 1 | −0.193 |

- Provisional share **0.40** (pass needs < 0.20). Between-language SD of mean log2 bits is only 0.134, so a
  translation switch of 0.04–0.19 is large next to it.
- With vie, swh, cmn, ind all at zero difference the share is **0.201**: G3 fails unless Tamil's 3-seed mean comes
  in closer by about 0.001 *and* the four missing languages differ from their main translations by almost
  nothing (any one at ±0.02 is enough to fail). Seed SD per run is ~0.003. Two of the four (cmn, ind) pair a
  1919 formal translation or a meaning-based one with a translation from English, so near-zero differences are
  unlikely. **Expect G3 to fail.**
- Still to run for the registered gate: bible-xt vie, swh, cmn, ind × 3 seeds and tam seeds 1–2 (14 BPE runs,
  ~5 runner-hours).

## 2. What a G3 failure triggers (prereg-v1 §2, §6; DEVIATIONS 2026-12-21)

- Outcome `G1a_or_G3_fails` → **the full sample**: all 50 languages of `data/bible/selection.csv` are generated
  (Esperanto is generated but used for RQ4 only; 49 confirmatory). `python scripts/synth.py phase2-plan
  --outcome G1a_or_G3_fails`, config `configs/synth_corpus_full.json` (new; identical to
  `configs/synth_corpus.json` except `outcome`).
- Corpus: 1,500 content specs (~1,250–1,300 kept), each realized in every language, kept only if it passes the
  automatic checks in every language and fits 6,000 bytes; split by spec-id hash (test 10%, dev 5%). About one
  New Testament of text per language.
- Training: arm `synth`, frozen Bible recipe (`configs/bible.yaml`), the Bible arm's design: BPE and byte, 3 seeds
  → **300 runs**.
- Analysis: H1–H4 rerun on the synthetic arm with the same tests and thresholds. **A hypothesis counts as
  supported only if both arms agree in direction** (§2). So with G3 failed, Bible-arm verdicts are provisional
  until the synthetic arm is in.
- Open, not settled by the prereg text: whether "replication of H4" means re-running the English/Hindi
  counterfactual variants on synthetic English/Hindi (about 25 variants × 5 seeds BPE ≈ 125 runs, ~45
  runner-hours, plus parses). Default if asked: yes for English only, as exploratory, after the 300 core runs.

## 3. Cost against the budget (~$100 cash beyond existing credits)

Token estimates from `phase2-estimate` (G1a_or_G3_fails, 1,500 specs): 26.4M output, 127M input tokens; 75,000
realization calls. Prices: Bedrock Gemma 4 26B-A4B $0.13/$0.40 per M; Claude Opus 5.5 $4/$20 per M, Batches 50%
off; Sonnet 5.6 $2/$10.

| item | when | route A: Mac Mini generates | route B: Bedrock generates |
|---|---|---|---|
| Generator bake-off, Claude judging (2,000 docs, Opus 5.5 batch) | before the corpus | $65–90 (≈$35–45 at 25 docs/language) | same |
| Bake-off, Bedrock Gemma 4 26B-A4B | before | $0.25 | $0.25 |
| Bake-off, NVIDIA free tier | before | $0 | $0 |
| Corpus generation | — | $0 cash (electricity ≈ $1–5) | **$27** (unverified whether AWS credits cover it) |
| Claude QA sample (20 docs/language, judge + round trip, Opus 5.5 batch) | after | $40 ($20 on Sonnet 5.6) | $40 |
| Training, 300 runs on GitHub-hosted runners | after | $0 (public repo) | $0 |
| **Total paid** | | **$75–130** (≈$75 with the 25-doc judge) | **$102–158** (≈$102) |

Fits the $100 cap only with the smaller bake-off judge, and on route B only if AWS credits pay for Bedrock or
the QA judge moves to Sonnet 5.6. Whether Claude API spend comes from cash or existing credits is not recorded
anywhere; Claude chat usage (Ultra) does not cover API calls.

Runner time:

| piece | runner-hours | basis |
|---|---|---|
| G3 completion (14 BPE runs) | ~5 | bible-xt BPE ~20 min/run |
| synth BPE, 150 runs | ~53 | Bible BPE: 156 runs took 54.8 h (median 20 min) |
| synth byte, 150 runs | ~190–225 | Bible byte so far: median 69 min, max 3 h; long-script languages chain |
| **synth core total** | **~250–280** | ≈ 31–35 h wall on all ~8 hosted slots this repo gets |
| Mac Mini generation (route A) | 1.1 / 3.8 / 11.3 days | at 400 / 120 / 40 output tok/s (not measured yet) |

## 4. Can it finish by Thursday Dec 24? No.

The critical path is sequential, and only the first step is free and fast:

1. **Name lists** (`build-name-lists`): Mac Mini, minutes, $0. Blocked from cloud sessions (Wikidata).
2. **Bake-off**: needs Somesh's NVIDIA, AWS and Anthropic credentials; Claude batches can take up to 24 h. ≥1 day.
3. **Generation**: route B is hours to a day depending on Bedrock quota; route A needs the Gemma download and a
   `corpus-bench` first, and the Mac Mini is busy with os-5mb/os-smax and the 40M arm (2 torch processes).
4. **QA + upload** (release asset, see below): hours.
5. **Training**: ~250–280 runner-hours on a hosted pool already committed to the Bible byte arm and ~1,000
   runner-hours of UN scale runs.

Best case with credentials today: corpus by Dec 23–24, training through the first week of January if the synth
arm gets the pool after the Bible arm. That is still well before the registered gate date (about Feb 8, 2027).

**For arXiv v1 (Thursday):** report G3 with its value (provisional while runs are missing), state that it
triggers the full synthetic replication, and label H1–H4 verdicts "Bible arm; replication pending" per §2. The
paragraphs are pre-written in `paper/scenarios/gates.md`; pick by the analysis verdict, never edit to fit.

## 5. Prepared for free (this PR)

- `scripts/g3_projection.py`: provisional G3 plus the "missing languages at zero" bound; rerun as bible-xt
  results land.
- `configs/synth_corpus_full.json`: the full-sample corpus config.
- Mock dry run of the whole pipeline at full size for 50 languages ($0, 13 min on 4 cores): 1,500/1,500 specs,
  75,000 realizations, assembled 1,500 specs × 50 languages (train 1,298, dev 60, test 142). Real generation
  will drop some specs; the mock drops none.
- `scripts/launch/build_synth.sh`: `data_build` for hosted runners. Downloads the assembled corpus from a GitHub
  release asset (`synth-corpus.tar.gz`, default tag `synth-corpus-v1`) and checks every split against
  `manifest.json`. Checked against the mock corpus (150 files, 0 mismatches).

Launch, once a corpus exists (not before):

```bash
gh api -X POST repos/pikulsomesh/same-content-different-grammar/actions/workflows/train-matrix.yml/dispatches \
  -f ref=main -f inputs[arm]=synth -f "inputs[langs]=@data/bible/selection.csv:lang" \
  -f inputs[tokenizers]=bpe -f inputs[seeds]=0,1,2 -f inputs[config]=configs/bible.yaml \
  -f inputs[data_root]=data/processed/synth -f "inputs[data_build]=bash scripts/launch/build_synth.sh synth-corpus-v1" \
  -f "inputs[data_key_files]=scripts/launch/build_synth.sh" -f inputs[max_parallel]=4
# then the same with tokenizers=byte
```

Since G3 failed (Dec 22), the group is in `configs/expected_runs.yaml` (arm `synth`, selection.csv, bpe+byte,
seeds 0–2), the analysis builds the synthetic arm and applies the §2 rule (`src/scdg/analysis/replication.py`), and
the upload, check, pilot and launch steps are in `docs/synthetic-handoff.md`.

## 6. Decisions for Somesh, when G3 is final (not blocking now)

1. Credentials for the bake-off (NVIDIA key, AWS Bedrock, Anthropic API) and go-ahead to spend.
2. Route A (Mac Mini, $0, days) or B (Bedrock, ~$27, hours). Recommendation: B if AWS credits cover it, since
   the Mac Mini is busy and its throughput is unmeasured; otherwise A after the Mac's scale runs.
3. Bake-off judge at 25 docs/language (~$35–45) to stay under $100. Recommended.
4. Whether Claude API spend counts against the $100 cash budget.

## 7. Route C: Colab GPU (Dec 22, chosen)

Somesh has 82 Colab compute units, so the corpus is generated on a Colab GPU at no extra cash cost:
`notebooks/synth_corpus_colab.ipynb` serves Gemma 4 26B-A4B with vLLM (bf16 on an 80 GB H100/A100 or RTX PRO 6000,
the RedHatAI FP8 checkpoint on a 40 GB A100) and runs `corpus-seeds`, `corpus-specs`, `corpus-bench`,
`corpus-realize` and `corpus-assemble` with config `configs/synth_corpus_colab.json` (preset
`vllm-gemma-4-26b-a4b`, 128 concurrent requests). Work happens on local disk and is copied to
`MyDrive/scdg-synth/` every 5 minutes, so *Run all* after a disconnect resumes. Name lists are built from
Wikidata inside the notebook (Colab can reach it). Output: `MyDrive/scdg-synth/synth-corpus.tar.gz` (assembled
corpus, manifest, name lists) and `synth-raw.tar.gz` (every spec and realization row). The corpus then goes up as
release asset `synth-corpus-v1` for `scripts/launch/build_synth.sh`.

Rough cost: 1,500 specs × 50 languages ≈ 75,000 documents (+~20% regenerations). Cell 5 measures documents/s
and prints the projected hours and units before the long step; budget guess 4–8 h on an 80 GB card
(30–80 units). The bake-off judge (paid Claude) is not a prerequisite; see DEVIATIONS 2026-12-22.
