# Synthetic content-identical corpus: specs, generation and the generator bake-off

This is the tooling for Phase 2 of the brief (section 8). Phase 2 only runs if the decision gate calls
for it; the bake-off can run earlier because it is cheap and tells us whether Phase 2 is feasible.
Code: `src/scdg/synth/`. Tests: `tests/synth/`. Config: `configs/synth_bakeoff.json`.

## Licenses and provider terms (checked 2026-12-20)

**Verify again before any live run.** Sources are linked so the check is quick.

| Model | License | NVIDIA build ID | Amazon Bedrock ID (price per 1M tokens in/out) |
| --- | --- | --- | --- |
| Gemma 4 31B (dense) | Apache 2.0 ([model card](https://ai.google.dev/gemma/docs/core/model_card_4.md), [Google blog](https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html)) | `google/gemma-4-31b-it` | `google.gemma-4-31b` ($0.14 / $0.40 in US regions) |
| Gemma 4 26B-A4B (mixture of experts, ~4B active) | Apache 2.0 | not hosted | `google.gemma-4-26b-a4b` ($0.13 / $0.40) |
| Qwen 3.5 (27B, 35B-A3B, 122B-A10B, 397B-A17B) | Apache 2.0 ([Qwen3.5 card](https://huggingface.co/Qwen/Qwen3.5-9B); other sizes assumed the same) | `qwen/qwen3.5-122b-a10b` (397B endpoint is deprecated) | not on Bedrock |
| Apertus 1.5 (8B, 70B) | Apache 2.0 **plus an Acceptable Use Policy** you must accept ([card](https://huggingface.co/swiss-ai/Apertus-v1.5-8B)); the policy's terms on outputs are not yet verified | not hosted | not hosted |

- **Outputs.** Apache 2.0 places no conditions on generated text, so all three families allow training on and
  releasing their outputs. Naming the generator in the dataset card is good practice. Read the Apertus usage
  policy before using Apertus.
- **NVIDIA free tier: fine for the bake-off, not for the released corpus.** The
  [NVIDIA API Trial Terms of Service](https://assets.ngc.nvidia.com/products/api-catalog/legal/NVIDIA%20API%20Trial%20Terms%20of%20Service.pdf)
  (dated 2025-09-19) limit use to "internal testing and evaluation purposes, not in production" (§1.4) and
  forbid distributing Generated Content to others (§4.2). A ~1.5B-token public corpus is distribution.
  NVIDIA may also use prompts and outputs to improve its products (§3.3) and can end access at any time (§11.2).
  Rate limits are not published; reports put them at ~40 requests per minute per key. This changes brief
  section 8g: **bulk generation must run on Bedrock (Gemma 4 only), another paid provider, or self-hosted weights.**
- **Bedrock.** Gemma 4 is served only on the OpenAI-compatible `bedrock-mantle` endpoint
  (`https://bedrock-mantle.{region}.api.aws/openai/v1`), authenticated with a Bedrock API key as a bearer token
  ([AWS docs](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-chat-completions-mantle.html)).
  Whether the $100 AWS promotional credit covers it is **unverified**: run a ~$1 test and read the invoice line.
  At the listed price the full corpus (~1.5B output tokens plus prompts) is roughly $700–900, far above the cash
  cap; this is the main open risk for Phase 2 (see "Open decisions").
- **Claude** only judges (fluency, faithfulness, round-trip extraction). Its outputs never enter specs, text or
  the released corpus. For the same reason the **spec filler is an open model, not Claude**: specs become corpus content.

## Content specifications

Schema: `src/scdg/synth/schema/content_spec.schema.json` (JSON Schema 2020-12). `scdg.synth.spec.validate_spec`
adds what a schema cannot check: unique IDs, references that resolve, an event order that is a permutation of
the events, concept IDs that exist in the pool and have the right kind (predicates are actions, entities are
things, properties and manner are properties), name slots `NAME_1..NAME_k`, every entity used, every "why"
question backed by a cause or purpose relation, and genre rules (dialogue needs two persons and speakers).

Changes from the example in the brief, all to keep English out of the spec:

- every concept is an integer **Concepticon ID**, including `setting.place`, entity `role`, event `manner`
  and `discourse.point` (a list of IDs, not an English phrase);
- `spec_version` is required, so later schema changes are visible in the data;
- events can also carry `polarity`, `modality`, `instrument`, `source`, `goal`, and for dialogue
  `speaker`, `addressee` and `speech_act`.

`tests/fixtures/synth/example_spec.json` is the brief's market example in this format.

### Concept pool

`data/synth/concept_pool.tsv` (1,024 concepts, committed, CC BY 4.0) is the
[World Loanword Database](https://wold.clld.org) meaning list (Concepticon list `Haspelmath-2009-1460`) joined
with the Concepticon master table, pinned to Concepticon data release v3.5.0. Only nouns, verbs, adjectives and
adverbs that WOLD found in at least 40 of its sample languages are kept (`REPRESENTATION >= 40`), so specs use
concepts most languages lexicalize; function words are excluded because grammar, not content, expresses them.
Rebuild with `python scripts/synth.py build-concept-pool`.

### Seeds

`scdg.synth.seeds.sample_seed(pool, i)` is a pure function of `(base_seed, i)`: topic (15 everyday topics, each
mapped to WOLD semantic fields), genre (narrative 40%, explanation 20%, dialogue 20%, description 10%,
procedure 10%), register, 2–6 events, relation types, target length (6–20 sentences), time of day, perspective,
number of persons, and menus of candidate concepts. The spec filler may only use concepts from the menus.

### Near-duplicates

Specs are almost entirely IDs, so near-duplicates are found by Jaccard similarity over language-neutral
features (concepts, predicates, predicate-role-filler triples, relation triples) with MinHash and
locality-sensitive hashing, instead of the text embeddings the brief suggests. No embedding model, no English.
Default threshold 0.8.

## Generation client

- `providers.py`: one stdlib client for any OpenAI-compatible endpoint (NVIDIA build, Bedrock mantle, a local
  `mlx_lm.server` for Apertus on the Mac Mini) plus `MockProvider` for $0 dry runs. Presets freeze model,
  sampling settings (each model card's recommendation) and prices.
- `runner.py`: resumable (each finished job is one fsynced JSONL row; rerun the same command to continue),
  rate-limited (token bucket; halves the rate for two minutes after a 429, honours `Retry-After`),
  retrying (exponential backoff on 429, 5xx and network errors), and budget-capped (requests, dollars or output
  tokens). Every row records provider, model, parameters, prompt version, tokens, cost and latency, so the paper
  can report which provider served each language. `python scripts/synth.py throughput <file>` gives output tokens
  per day per provider, for the brief's fallback trigger.
- Nothing calls an API without `--live`, and a live run refuses to start unless the key is in the environment
  (`NVIDIA_API_KEY`, `AWS_BEARER_TOKEN_BEDROCK`).

## Checks

- **Round trip** (`roundtrip.py`): a judge reads the generated text back into a spec, choosing concepts from a
  shuffled menu of the spec's own Concepticon IDs plus distractors. Scores compare entities, predicates,
  predicate-role-filler triples, tense, polarity, relations and event order (Kendall tau). Persons are compared
  by count and sex because names differ by language. All scores are in [0, 1].
- **Automatic** (`checks.py`): share of letters in the expected ISO 15924 script; GlotLID language ID if
  `fasttext` and the GlotLID `model.bin` are available locally (set `glotlid_model` in the config); sentence count
  against the spec (skipped for Thai, which has no sentence punctuation); UTF-8 bytes against the English
  realization divided by the language's expected byte premium (`byte_premiums` in the config; fill from FLORES);
  leaks of spec identifiers, name slots, JSON or meta-commentary; ASCII words in non-Latin-script text.
- **Claude judging** (`anthropic_batch.py`): batch requests for `claude-opus-5-5` (Message Batches, 50% price) with a
  fluency / faithfulness / naturalness rubric (`prompts.JUDGE_RUBRIC`). `export-batch` writes the file; submitting
  it is a separate, deliberate step.

## Bake-off

Config: `configs/synth_bakeoff.json`. Defaults: 50 specs in 10 languages: the brief's highest-risk languages
still in the revised sample (Guarani, Māori, Uyghur, Quechua, Odia, Burmese), the two lowest-resource additions
(Iñupiaq, K'iche'; Khmer left the sample), plus Hindi and English. Candidates Gemma 4 31B and Qwen 3.5
122B on NVIDIA (free trial, evaluation only), Gemma 4 26B-A4B on Bedrock, and Apertus 1.5 8B served locally.
I read "~50 documents per model" as 50 specs in each language, 500 documents per candidate.

```bash
python scripts/synth.py bakeoff-all                  # full dry run with the mock provider, $0
# live, one step at a time (each step resumes if interrupted):
python scripts/synth.py bakeoff-seeds --live
python scripts/synth.py bakeoff-specs --live
python scripts/synth.py bakeoff-realize --live --candidate nvidia-gemma-4-31b   # repeat per candidate
python scripts/synth.py bakeoff-check --live
python scripts/synth.py bakeoff-export-batch --live --stage roundtrip_extract
python scripts/synth.py bakeoff-export-batch --live --stage judge
#   submit both files with the Anthropic Message Batches API, download results, then:
python scripts/synth.py bakeoff-ingest-batch --live --stage judge results.jsonl
python scripts/synth.py bakeoff-report --live
```

**Selection rule** (`bakeoff.select`; propose adding it to the pre-registration before the live bake-off):
a candidate is eligible if, in every bake-off language, language ID passes on at least 90% of documents and all
automatic checks pass on at least 80%. Eligible candidates are ranked by mean judge quality
((fluency + faithfulness) / 2) across languages; candidates within 0.1 of the best are ranked by their worst
language, then by mean round-trip score.

**Rough live cost.** Generation is about $0.25 per candidate on Bedrock and $0 on NVIDIA. Claude judging and
round-trip extraction of 2,000 documents is roughly $65–90 of the plan's API credit at batch prices; halve it by
judging 25 documents per language.

## Phase 2: the corpus itself (only if the gate calls for it)

Code: `src/scdg/synth/phase2.py`. Config: `configs/synth_corpus.json`. Tests: `tests/synth/test_phase2.py`.
Everything below runs for $0 with the mock provider; nothing calls an API without `--live`.

### Which languages (fixed rule, written before the gate is decided)

`python scripts/synth.py phase2-plan --outcome <outcome>` (or `--gate-json <analysis gate output>`):

- `all_pass`: nothing is generated.
- `G1a_or_G3_fails`: the full sample in `data/bible/selection.csv` (Esperanto for RQ4 only, so 49 confirmatory).
- `only_G2_fails` ("about 20, prioritizing verb-final and agglutinative"): 20 languages in four cells of
  word order × morphology (`typology/data/features_coded.csv`, columns `word_order`, `morph_type_prereg`),
  quotas SOV+agglutinative 6, SOV+other 4, non-SOV+agglutinative 4, SVO+other 6. That gives 14 of 20 in the
  priority group while keeping 10 vs 10 on both contrasts, so H1 (SOV vs SVO) and H2 can still be replicated.
  English is always in. Within a cell the language whose family has the fewest picks so far is taken next,
  ties in `selection.csv` order. Today's result:
  tam tur jpn kor som quy | mya ipk hin amh | fin ind swh gug | eng tha vie luo cmn yor.
  A language the bake-off rules out (`--exclude`) is replaced by the next one of its cell.

### Pipeline

```bash
python scripts/synth.py corpus-all                 # full-size dry run, mock provider, $0 (~5 min)
# live, on the Mac Mini with the generator served locally (mlx_lm.server on :8080):
python scripts/synth.py corpus-bench --live --limit 24 --workers 1,4,8   # measure tokens/s first
python scripts/synth.py corpus-seeds --live
python scripts/synth.py corpus-specs --live
python scripts/synth.py corpus-realize --live      # resumable; rerun to continue
python scripts/synth.py corpus-summary --live
python scripts/synth.py corpus-assemble --live     # -> data/processed/synth/<lang>/
```

- Seeds use base seed 20270101 (the bake-off used 20261220), so no corpus spec repeats a bake-off spec.
  `max_sentences` 12 keeps documents near verse scale (mean ~10.6 sentences).
- Spec filling and realization default to `local-gemma-4-26b-a4b`. A live corpus run **refuses** NVIDIA
  free-tier presets (evaluation-only terms).
- Realizations that fail the automatic checks are regenerated (new job id per attempt, all attempts kept), up
  to 3 times. The length check compares each text with the English text of the same spec against the FLORES
  byte premium, with a wide tolerance (×/÷ 2).
- **Assembly keeps a spec only if it passed in every language** and fits the byte context (6,000 bytes, under
  the trainer's 6,144) in every language, so the corpus stays content-identical. Splits come from a hash of the
  spec id (test 10%, dev 5%), independent of which specs survive. Output follows the Bible data contract:
  `train.txt`, `dev.txt`, `test.txt` and `*_ids.txt`, one document per line, test line i = the same spec in every
  language; plus `provenance.tsv` (spec → realization job) and `manifest.json` (generator, prompt ids, sha256).
- Training: the frozen Bible recipe unchanged (`configs/bible.yaml`), arm `synth`. With ~1,250 kept documents a
  language gets about one New Testament of training text (~170–225k English words) and a test set (~125
  documents) of the size of the Bible test books.

### Cost and time

`python scripts/synth.py phase2-estimate` (add `--calibrate <realize JSONL>` to replace the token guesses with
bake-off measurements). Assumptions: ~22 output tokens per English sentence, scaled by byte premium^0.8 for
other languages; 1,600 prompt tokens per realization; 85% of seeds become kept specs; 20% regeneration overhead;
Claude QA on 20 documents per language (judge + round trip, `claude-opus-5-5` at $4/$20 per M tokens, Batches
50% off). Mac Mini days count prompt processing at 10× the decode rate.

| outcome | n_specs | n_languages | eng_words_per_lang | output_Mtok | input_Mtok | bedrock-gemma-4-26b-a4b_usd | bedrock-gemma-4-31b_usd | mac_40tok/s_days | mac_120tok/s_days | mac_400tok/s_days | claude_qa_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|
| only_G2_fails | 1,500 | 20 | 225,004 | 11.9 | 53.8 | 11.76 | 12.3 | 5.0 | 1.7 | 0.5 | 16.0 |
| only_G2_fails | 3,000 | 20 | 450,008 | 23.8 | 107.7 | 23.52 | 24.6 | 10.0 | 3.3 | 1.0 | 16.0 |
| only_G2_fails | 15,000 | 20 | 2,250,042 | 119.1 | 538.4 | 117.61 | 122.99 | 50.0 | 16.7 | 5.0 | 16.0 |
| G1a_or_G3_fails | 1,500 | 50 | 225,004 | 26.4 | 127.3 | 27.1 | 28.37 | 11.3 | 3.8 | 1.1 | 40.0 |
| G1a_or_G3_fails | 3,000 | 50 | 450,008 | 52.8 | 254.6 | 54.2 | 56.74 | 22.6 | 7.5 | 2.3 | 40.0 |
| G1a_or_G3_fails | 15,000 | 50 | 2,250,042 | 263.8 | 1,272.8 | 270.99 | 283.72 | 113.2 | 37.7 | 11.3 | 40.0 |

**Reading it against the ~$100 cash cap.** The default corpus (1,500 specs) is cheap anywhere: about $12
(20 languages) or $27 (50 languages) on Bedrock Gemma 4 26B-A4B, or $0 cash on the Mac Mini, where it takes
2–11 days depending on throughput we have not measured yet. Adding the Claude QA sample brings the paid total to
about $28 (20 languages) or $67 (50 languages) if generation runs on Bedrock, and $16 / $40 if it runs on the Mac
Mini. The brief's original ~1.5B-token scale is out of reach in both money and time; the 15,000-spec rows show
that even 10× the default (2M+ English words per language) costs $118–$271 on Bedrock. **Recommendation: Mac
Mini first (measure `corpus-bench`), Bedrock as the fallback if it is slower than ~60 output tokens/s** (default
corpus for 50 languages would then take over a week). Whether the AWS credit covers Bedrock is still unverified.

The bake-off has to run before any of this (it picks the generator and the `--exclude` list). Its Claude judging
of 2,000 documents is the single largest paid item (roughly $65–90 of API credit at batch prices); judging 25
documents per language halves it.

## Decisions (Dec 20, 2026) and what is still open

Defaults Somesh can revisit:

1. **Where to generate the full corpus** is deferred until the decision gate says synthetic data is needed.
   The plan is to **self-host Gemma 4 26B-A4B on the Mac Mini** (now dedicated to this project; preset
   `local-gemma-4-26b-a4b`, ~4B active parameters) or to cut the corpus (10M words per language, or fewer
   languages). Bedrock at ~$700–900 is not the plan. The bake-off still includes Gemma 4 26B-A4B on Bedrock
   (about $0.25), because it is the same model the Mac Mini would serve. Measure Mac Mini tokens per second
   before committing: at 1.5B output tokens, every 100 tokens/s is about 170 days of continuous generation, so a
   full-size corpus needs either high batched throughput or the cut.
2. **Names come from fixed per-language lists** (`data/synth/names/<lang>.tsv`, `names.py`), length-matched,
   assigned deterministically per (spec, language, slot), and the mapping is stored in each realization's
   `meta.names`. Build them with `python scripts/synth.py build-name-lists` from a machine that can reach
   `query.wikidata.org` (blocked from the cloud session that wrote this code). Until a list exists, that language
   falls back to generator-chosen names and the row says `names_mode: localized`.
3. **Apertus stays optional**, lowest priority: run `local-apertus-8b` on the Mac Mini only when it is not
   training. Its usage policy must be read first.

Still open:

- **Language-ID labels** for Quechua (`quy_Latn`), Guarani (`gug_Latn`) and Iñupiaq (`esk_Latn`) must match
  the Bible translations chosen; GlotLID may not have a label for Iñupiaq at all, in which case the script check
  is the only automatic language check for it.
- Whether the AWS credit covers Bedrock Gemma 4 (check the invoice after the bake-off).
