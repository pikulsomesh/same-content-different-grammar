# Pre-registration: Same Content, Different Grammar (v0)

Version v0, December 20, 2026. Editable source: the project's Claude Doc; this file is the record of truth once tagged `prereg-v1`.

## Status and design changes from the brief

This is the working version (v0), accepted by Somesh on December 20, 2026. It turns the brief’s H1–H4 and G1–G3 into tests with fixed thresholds. Twelve changes to the brief’s design are listed below and marked **\[Proposed\]** where they appear. The FREEZE values in §3 are filled and the file is tagged prereg-v1 before any held-out book is scored; changes after that go in the deviations log.

| # | Issue in the brief | Why it matters | Proposed fix |
| --- | --- | --- | --- |
| 1 | H1 is a null (“does not predict”). | A non-significant result cannot confirm a null; reviewers will call it absence of evidence. | Equivalence test (two one-sided tests, TOST) against a pre-stated smallest effect size of interest (SESOI) of 5% of mean bits per verse. |
| 2 | Controls include tokens per document and type-to-token ratio (TTR). | Both are caused by morphology and script. Controlling for them removes the very effects H2 and H3 test (a “bad control”, post-treatment bias). | Keep them out of the confirmatory models; report them only as exploratory mediators. |
| 3 | Byte premium is both a “control” and the H3 predictor. | H3 cannot be tested if its predictor is entered first as a control. | Byte premium belongs to the writing-system block, never to the controls. |
| 4 | G1 pools seed and tokenizer agreement. | A BPE-versus-byte ranking difference is a finding, not noise; it would wrongly trigger synthetic generation. | Split into G1a (seed stability, gate) and G1b (tokenizer agreement, reported, not a gate). |
| 5 | G2 uses Spearman’s rho over 6 languages. | With n = 6, one swap of two languages two ranks apart gives rho = 0.77 and fails. The gate is close to a coin toss. | Keep rho ≥ 0.8 but add a bootstrap rule over seeds (see G2). Optionally add 4–6 Europarl or Bible-scale-up languages. |
| 6 | G3 measures “translation style” with one translation per language. | Style is then confounded with language, and if most picks are meaning-based it has almost no variance, so G3 passes trivially. | Train 2+ translations for 8 languages that have them; compare within-language to between-language variance. |
| 7 | Per-language BPE with 4,096 tokens for Mandarin and Japanese. | Character-level BPE cannot even cover their character inventories; unknown tokens make bits undefined. | Byte-level BPE (byte fallback) for every language, so every string is encodable. |
| 8 | Verb-initial languages are few (Welsh, Māori, Malagasy, Tagalog, partly Arabic). | Any VSO estimate rests on 4–5 languages. | H1’s confirmatory contrast is SOV versus SVO only; verb-initial is exploratory. |
| 9 | Unit of analysis. | Word order and morphology vary by language, not verse. Thousands of verses do not add power for them; the effective sample is 49 confirmatory languages in 17 families. | Satterthwaite degrees of freedom and a language-level bootstrap for every typology test. |
| 10 | Counterfactual transforms differ in information. | Reordering keeps information; pro-drop deletes it, so its bits fall for a trivial reason. | H4 confirmatory on information-preserving transforms only; lossy ones exploratory. |
| 11 | Parser errors in counterfactuals. | Stanza or spaCy mistakes add irregularity to transformed text only, which by itself raises surprisal (Mayer Martins et al. 2026). | Compare each transform with a parse-and-relinearize “identity” control, not the raw base text. |
| 12 | Several knobs are still ranges (“1–3M parameters”, “fixed number of epochs”). | A pre-registration that leaves them open allows choosing after seeing results. | Freeze exact values in §3 from the hyperparameter pilot, before the held-out books are scored. |

Decided December 20, 2026: SESOI of 5% (issue 1); expand the scale arm to 10–12 languages (issue 5); timestamp with a git tag only (§8). Somesh accepted the proposed fixes as the working version, to be revised through the deviations log as the analysis evolves.

## 1. Abbreviations and terms

| Term | Meaning |
| --- | --- |
| AUC | Area under the curve; here, the area under a learning curve |
| BPE | Byte-pair encoding, a subword tokenizer learned from data |
| CI | Confidence interval (95% unless stated) |
| G1–G3 | The three pre-registered decision-gate checks |
| GPT-2 | Generative Pre-trained Transformer 2, the decoder-only architecture used |
| H1–H4 | The four pre-registered hypotheses |
| ICC | Intraclass correlation coefficient: share of variance between groups |
| IPA | International Phonetic Alphabet |
| LM | Language model |
| LMM | Linear mixed-effects model: regression with fixed effects plus random effects for grouping factors |
| ML | Maximum likelihood; REML is restricted maximum likelihood |
| NT / OT | New Testament / Old Testament |
| OSF | Open Science Framework, a public registry for pre-registrations |
| RQ1–RQ4 | The four research questions |
| R² (marginal) | Share of variance explained by fixed effects alone in an LMM (Nakagawa and Schielzeth) |
| SESOI | Smallest effect size of interest: the smallest difference treated as meaningful |
| SOV / SVO / VSO | Subject–object–verb / subject–verb–object / verb–subject–object dominant word order |
| Surprisal | Negative log-probability; summed over a text in bits (log base 2), it is the text’s code length |
| TOST | Two one-sided tests, an equivalence test |
| TTR | Type-to-token ratio |
| UN | United Nations (Parallel Corpus v1.0) |
| WALS | World Atlas of Language Structures |
| Agglutinative / fusional | Morphology where each affix carries one meaning / where one affix fuses several meanings |
| Byte premium | Bytes a language needs to encode the same content as English (Arnett, Chang and Bergen 2024) |
| Counterfactual variant | A copy of a corpus with exactly one grammatical feature changed by a deterministic rule |
| Information-preserving transform | A transform whose output can be mapped back to the input exactly (e.g., reordering), so no content is added or lost |

## 2. Study overview and confirmatory scope

The confirmatory tests of H1–H3 run on the Bible arm; H4 runs on the Bible counterfactual arm. Every other analysis is labelled exploratory. The study trains small monolingual GPT-2 language models (LMs) from scratch, one per language, with an identical recipe, and compares how many bits each needs to encode the same held-out content.

**Research questions**

1. RQ1 (which): with content fixed, do monolingual LMs differ in how fast and how well they learn different languages?
2. RQ2 (why): which typological layers (word order, morphology, writing system, pragmatics) explain those differences?
3. RQ3 (cause): when one grammatical feature of the same corpus changes and nothing else, how much does learning change?
4. RQ4 (design): does an engineered language variant or a structured representation beat every natural language? *(Exploratory only.)*

| Arm | Languages | Data | Role in this registration |
| --- | --- | --- | --- |
| Bible | 50 (Indo-European capped at 15) | eBible, one translation per language, verse-intersected | **Confirmatory** for H1–H3; gate checks G1 and G3 |
| Bible counterfactual | English and Hindi bases, about 12 variants | Same Bible text, one feature changed | **Confirmatory** for H4 |
| UN scale | 6 (Arabic, Chinese, English, French, Russian, Spanish) | UN Parallel Corpus, 5 / 50 / 500 MB | Gate check G2; scale replication (exploratory) |
| Synthetic (only if the gate triggers it) | 20 or 50 | Generated from content specifications | **Confirmatory replication** of H1–H4, with the same tests and thresholds, registered here in advance |
| Robustness (Llama-style, byte-only, 30M scale) | 6–12 | Subsets of the above | Exploratory |

The UN arm cannot test H1 or H2 on natural languages: it has no verb-final language and no agglutinative language. A scale counterfactual on UN English (SOV relinearization versus identity at 5, 50 and 500 MB) is therefore \*\*confirmatory\*\* for H1b. **\[Proposed\]** If the synthetic arm runs, its H1–H4 results are reported beside the Bible results, and a hypothesis counts as supported only if both arms agree in direction; disagreement is reported as such.

**Esperanto is excluded from the confirmatory H1–H3 models.** It is a constructed language with no family and a deliberately regular design, so it would act as an outlier by construction rather than as a sample of natural typology. It is trained with the Bible arm and used in RQ4 (exploratory) as a natural benchmark for an engineered language. H1–H3 therefore use 49 languages.

Hyperparameter pilots use only the training books of English, Turkish and Mandarin. No pilot or debugging run may score the held-out test books before this document is timestamped.

**Disclosed breach of this rule:** a 3-job pipeline pilot at 23:48 UTC on December 20, 2026 (arm bible-pilot, byte tokenizer, seed 0, provisional config) ran before the trainer had its evaluation-split guard and scored the test books. Two final values reached the logs: Mandarin byte at 278 bits per verse (read) and English byte (present, not read); Hindi timed out. No cross-language comparison was made, the outputs are excluded from results/, and the provisional config differs from the frozen one. All later pilots use --eval-split dev. The event is logged in DEVIATIONS.md and reported in the paper.

## 3. Data, models and frozen recipe

Every value in this table is fixed before any held-out book is scored; cells marked FREEZE are filled from the pilot and then locked in the timestamped version.

**Bible data**

- Source: [eBible corpus](https://github.com/BibleNLP/ebible), one translation per language, chosen by a written rule: permissive license first, then full Bible over New Testament (NT) only, then meaning-based over literal. The chosen translation IDs are listed in an appendix before training.
- Identical content: keep only verses present in every chosen translation. If any language has NT only, all languages use NT only.
- Test split: whole held-out books, identical across languages. **\[Proposed\]** The 50-language intersection is NT only: 6,823 alignment units. Test books: Galatians, Ephesians, Philippians, Colossians, 1–2 Thessalonians, James, 1 Peter (673 units, 9.9%). Dev books, used only for selection (RQ4 feature selection and the dev-best checkpoint), never as an outcome: 1–2 Timothy, Titus, 2 Peter, Jude. All other books, including Romans, 1 Corinthians and Hebrews, are training data. The split is implemented in data/bible/prepare\_bible.py. Text normalization removes zero-width space (U+200B), byte-order mark (U+FEFF) and left/right-to-left marks (U+200E, U+200F) and keeps ZWNJ and ZWJ. KJV-style epistle subscriptions appended to the last verse of Romans–Hebrews (Portuguese, Thai) are cut. A chapter whose verses largely repeat another chapter in some language (a source error) is dropped in every language. Verse ranges merged in some translations (e.g., “16–17”) are merged identically in all languages.
- Typological features coded from WALS and Grambank by a written codebook, before training, with the WALS chapter for each feature.

| Setting | Bible arm value | Status |
| --- | --- | --- |
| Architecture | GPT-2 decoder: LayerNorm, GELU, learned absolute positions, tied embeddings | Fixed |
| Size | 4 layers, width 128, 4 heads: 1,448,704 parameters with BPE (4,096 vocabulary) and 1,612,672 with bytes (6,144 positions); 793,344 non-embedding parameters in both. Same for all languages | Frozen (PR 106) |
| Context length | 1,024 positions for BPE and 6,144 for byte-level runs (longest byte unit 5,146 positions); each verse is its own sequence, starting from a beginning-of-sequence token, never truncated (training fails before it starts if any verse exceeds the context; the run log records the context used and truncated verses, which must be 0). Batches pad only to the longest verse in the batch, so the cap costs no compute | **\[Proposed\]** |
| Tokenizer A (primary) | **\[Proposed\]** Byte-level BPE (byte fallback), 4,096 vocabulary, trained per language on that language’s training books only | Fixed once approved |
| Tokenizer B (control) | Raw UTF-8 bytes, 256 symbols, all 50 languages | Fixed |
| Optimizer and schedule | AdamW, cosine decay, warmup; learning rate, weight decay and batch size from a pooled sweep on English, Turkish and Mandarin training books (NT; the pilot held out Mark as its dev book; in the main arm Mark is a training book). Selection rule, fixed before any run: lowest mean over the three languages of log₂(final dev bits per verse / best score in that language); ties within 0.002 go to the cheaper setting (scripts/sweep/aggregate.py). Frozen: AdamW (β 0.9, 0.95), peak learning rate 2e-3, weight decay 0.3, warmup 2% of steps, cosine decay to 10% of peak, gradient clipping 1.0, dropout 0.2. One recipe for both tokenizers; the byte checks preferred learning rate 4e-3 and the frozen point was not run on bytes, so byte models may sit slightly further from their own optimum. Evidence: results/sweep/FREEZE.md (233 pilot runs on eng-engfbv, tur-turytc, cmn-cmn\_cu89s; NT training books only; only Mark scored; pooled-score seed SD about 0.002; the winner 0.0032 ties the next point 0.0052 under the 0.002 rule at equal cost, so the lower score stands) | Frozen (PR 106) |
| Batch | 32 verses per batch for all languages, so steps per epoch are equal across languages | Fixed |
| Epochs | 40, same for all languages (the compute cap fixed before the last pilot stage; at this setting final vs dev-best is +0.36% English, +0.19% Turkish, 0 Mandarin, best epochs 38, 38, 40) | Frozen (PR 106) |
| Seeds | 3 (0, 1, 2), seeding initialization and data order | Fixed |
| Checkpoints | Every 5% of training (20 per run) | Fixed |
| Framework | PyTorch, for the whole arm | Frozen (PR 106) |
| Runs | 50 languages × 3 seeds × 2 tokenizers = 300 | Fixed |

**Counterfactual variants:** English and Hindi bases parsed with one dependency parser (version pinned). Each transform is a deterministic rule written as code and unit-tested before training; the code commit hash is recorded here. Variants and the 2 × 2 word-order × case design follow §12 of the brief; each runs 3 seeds with tokenizer A.

**UN arm:** six-way aligned subcorpus, slices of 5, 50 and 500 MB per language taken as the same aligned lines in every language (content-matched, so byte sizes differ by language; slice size is set by the English side). About 10M parameters, 3 seeds. Training budget (decided December 21, 2026): 10 epochs at 5 and 50 MB and 2 epochs at 500 MB (still twice the tokens of the 50 MB tier; 10 epochs at 500 MB would be about 1.1B tokens and 40 hours per run); 10 epochs on both OpenSubtitles slices. Learning rate and batch size for every scale-arm model (UN six, H1b variants and controls, OpenSubtitles) come from a variant-blind check, run by this fixed rule after the tag and before any scale run: raw UN English at 50 MB (un-50mb/eng; the parse-relinearize identity variant equals it up to tokenization-level spacing, and no transformed variant is used), 1 epoch, learning rate 5e-4, 1e-3 or 2e-3 × batch 32 or 256 sentences, scored on UN dev documents only; lowest dev bits wins, ties within 0.002 go to the larger batch. The scale arm keeps dropout 0.1 and weight decay 0.1 (its inherited values, not tuned on the Bible pilot, which is 100 to 500 times smaller), AdamW with the same β, warmup, schedule and clipping as the Bible arm, and the epochs above; configs/scale.yaml pins them. The identity models are also scored on FLORES+ English in bits per character, beside Goldfish English at 5, 10 and 100 MB, to show the training regime (descriptive). Test set: one fixed set of held-out documents, identical across languages.

**OpenSubtitles scale set:** English-pivot multi-way alignment over 10 languages (data pipeline in repository PR 4). Slices at 5 MB and S\_max English-side bytes, nested, about 10M parameters, 3 seeds. S\_max = 15 MB: the 10-language overlap is 19.7 MB of English (632,706 rows), about 16 MB after test and validation splits (measured on the Mac Mini, December 21, 2026). All 10 languages are kept. The 5-to-15 MB range is only a 3× span, far short of the UN arm’s 100×, so this set says little about scale and is reported as a secondary check.

## 4. Outcome metrics

The primary outcome is verse surprisal in bits at the final checkpoint; per-token perplexity is never a headline metric because token units differ across languages.

| Metric | Definition | Role |
| --- | --- | --- |
| Verse surprisal, *b*(v, l, s) | Sum over tokens of −log₂ p(token \| preceding tokens of verse v), for language l and seed s, including the end-of-sequence token, at the final checkpoint | **Primary** (H1–H3, G1, G3) |
| Relative surprisal | *Total test-set bits divided by the number of characters in the English test set (bits per English character), so languages share one denominato*r | Display only; all tests use log *b* |
| Learning speed (AUC) | Area under the curve of mean test-set surprisal against fraction of training content seen, trapezoid rule over the 20 checkpoints, divided by the final surprisal of the same run | **Primary** for H4 |
| Compute-normalized surprisal | Surprisal against training FLOPs (6 × parameters × tokens) | Exploratory |
| Task quality | chrF++ (character n-gram F-score) and exact match on in-language tasks | Exploratory (synthetic arm only) |
| Grammar probes | MultiBLiMP minimal-pair accuracy, where covered | Exploratory |

**Why log bits:** surprisal is right-skewed and effects are expected to be multiplicative (a 5% harder language is 5% harder on long and short verses alike), so every model uses log₂ *b*. A coefficient of 0.07 on the log₂ scale is about a 5% difference.

**Why AUC is normalized:** raw AUC mostly restates final surprisal. Dividing by the final value isolates the *shape* of the curve, which is what H4 is about (speed when endpoints converge).

**Content exposure:** equal epochs over equal content means token-hungry languages get more compute. The confirmatory analyses use content exposure; the compute view is exploratory.

## 5. Hypotheses and their exact tests

Each hypothesis has one primary test, one decision rule and three possible verdicts: supported, refuted or inconclusive. The significance level is α = 0.05; equivalence tests use 90% CIs, as TOST requires. **\[Proposed\]** SESOI = 5% difference in verse bits, which is ±0.070 on the log₂ scale; this is half the roughly 10% SOV penalty Arzt et al. (2026) report at 1 GB, so an effect that size would be detected.

### H1: Word order does not predict final learning

*Statement:* With content identical, dominant word order (SOV versus SVO) does not change final verse surprisal by 5% or more.

- **Data:** Bible arm, tokenizer A, final checkpoint, all 3 seeds.
- **Predictor:** WALS 81A coded SOV, SVO or other (verb-initial and no-dominant-order). Only the SOV–SVO contrast is confirmatory **\[Proposed\]**; counts per order come from the typology codebook for the final sample.
- **Model:** *log₂ b \~ word order + writing-system block (log byte premium, script type, space separation) + controls + (1 | verse) + (1 | family) + (1 | language) + (1 | language:seed). Controls are listed in §7. The writing-system block is included because SOV languages in the sample are mostly abugida-script with high byte premium; script is not caused by word order, so adjusting for it is not post-treatment. A simulation with zero word-order effect showed the unadjusted model reporting a spurious SOV penalty of about 12%.*
- **Test:** TOST on the SOV–SVO coefficient with bounds ±0.070.
- **Verdict:** supported if the 90% CI lies inside ±0.070; refuted if the 95% CI excludes 0 *and* the point estimate lies outside the bounds; inconclusive otherwise.
- **Secondary (still registered):** the unadjusted model (word order + controls only), the model also adjusted for the morphology block, and the primary model with tokenizer B. Divergence from the primary is reported, not used to change the verdict.

**Power (registered before the tag):** SOV and writing system are entangled in this sample (8 of 9 abugida languages are SOV), so after the writing-system adjustment the SOV–SVO contrast rests on about seven alphabetic-script SOV languages. Script type has two single-language levels, logographic (Mandarin) and mixed (Japanese); their dummies fit those two languages exactly, so neither carries information on the word-order or morphology contrast. They are kept as coded rather than merged, and refit (b) of the H3 writing block, which replaces script type with continuous measures, shows the result without them absorbed. The probability that H1 is supported when the true effect is zero depends on the between-language residual SD after the writing adjustment (simulation on the final sample: 49 languages, 17 families, 18 SOV vs 23 SVO; 500 draws per cell; python -m scdg.analysis power):

| Residual SD (log₂ bits) | P(H1 supported \| effect 0), no family SD | with family SD | H2 90% CI width | P(H2 supported \| effect 0) |
| --- | --- | --- | --- | --- |
| 0.03 | 1.00 | 1.00 |  |  |
| 0.05 | 0.91 | 0.86 | 0.088 | 0.61 |
| 0.07 | 0.50 | 0.37 | 0.132 | 0.15 |
| 0.10 | 0.09 | 0.06 | 0.178 | 0.03 |
| 0.15 | 0.00 | 0.00 |  |  |

False equivalence at a true effect of exactly 0.070 is 0.02–0.06. **Rule:** the realized writing-adjusted residual SD is reported with H1 and H2. If it exceeds 0.07, H1 and H2 are labelled low-powered, an inconclusive verdict is reported as expected rather than as evidence, and the weight of the word-order claim rests on H1b and the Bible SOV counterfactual, and of the morphology claim on H2b. The SESOI is not changed.

### H1b: The word-order effect does not grow with data size (scale counterfactual)

*Why:* Arzt et al. (2026) find no SVO–SOV gap at 5 MB but an SOV penalty of about 10% at 100 MB–1 GB. The Bible arm is about 1 MB per language and the UN six contain no SOV language, so H1 alone cannot test the claim where it appears.

*Statement:* With content identical, relinearizing English to verb-final order changes final surprisal by less than 5% at every data size up to 500 MB.

Primary variant (changed December 21, 2026, second internal review): verb-final English (X-O-V). Subject, objects, obliques and adverbials all precede the verb; prepositions and noun-phrase order are unchanged. This is the order type of the SOV languages behind the Arzt et al. gap (Hindi, Turkish, Japanese, Korean, Persian, Tamil). The core S/O/V permutation registered before (S-O-V-X, obliques after the verb, a rare type) is kept as a secondary variant at the same sizes and is the variant of H4 prediction 1. If the verb-final transform fails its unit tests or the parser-agreement threshold (§5 H4), S-O-V-X becomes primary again and the switch is logged. Neither is a typologically complete SOV language, and results are described that way. Expectations: the brief’s claim is no cost; dependency-length minimization predicts a cost for inharmonic orders (verb-final with prepositions, and S-O-V-X) and none for the consistent head-final variant. H1b tests the brief’s claim at UN scale and H4 prediction 1 tests the dependency-length view at Bible scale; they are rival predictions, and each outcome is reported against both.

- **Data:** UN English slices of 5, 50 and 500 MB (the nested slices used by the UN arm, same held-out test documents). Two confirmatory variants: verb-final relinearization and the parse-relinearize identity control, built with the same pinned parser and code as the Bible counterfactual arm.
- **Models:** about 10M parameters at every size (fixed, not scaled), tokenizer A trained per variant, 3 seeds, same recipe as the UN arm.
- **Test:** at each size, TOST on log₂ *b* of verb-final minus identity, with bounds ±0.070, using the H4 random structure (1 | document) + (1 | seed) + (1 | variant:seed). Also the slope of the verb-final penalty over log₂(size), reported with its 95% CI. With three sizes the slope is descriptive, and it is read as evidence of growth only if the positive control’s cost does not shrink with size.
- **Verdict:** supported if all three sizes pass TOST; refuted if at any size, after Holm correction across the three sizes, the CI excludes 0 and the estimate lies outside ±0.070 (support needs all three sizes to pass and takes no correction); inconclusive otherwise. A refutation is further described by the registered slope: a positive slope (cost grows with size) is the pattern Arzt et al. report; a flat or negative slope refutes H1b without supporting their scale claim. Power (analytic, registered before the tag): H1b can be supported only if the run-level SD of log₂ b is below about 0.03 with 3 seeds, and below about 0.02 at the single-seed 500 MB tier; the realized run-level SD is reported with the verdict.
- **Secondary:** a consistently head-final variant (case marking with the confirmatory case\_pron + SOV + postpositions + prenominal relatives, as in RQ4’s consistent\_head\_final and the Bible H4 variant; parser pinned to Stanza 1.15.1) at the same sizes, and the natural OpenSubtitles Turkish and Persian results against English as a looser, non-counterfactual complement.
- **Limits:** relinearized English is not natural SOV language (no case marking, no head-final morphology); parser errors at scale are reported as the share of sentences changed and a 100-sentence hand check per size.
- **Order:** built and registered before any UN run is scored.

  **Single seed at 500 MB (decided December 21, 2026):** the 500 MB tier first runs seed 0 only; seeds 1–2 follow when compute allows. One run per variant cannot estimate run-to-run variance, so until then the 500 MB test borrows the run-level variance from the 5 and 50 MB tiers (a joint model across sizes that assumes the same run-level variance at every size), which is conservative because run-to-run variance usually falls with data, and the H1b verdict is reported as **provisional**. The final H1b verdict requires 3 seeds at 500 MB.

**Positive control (manipulation check, registered):** a deterministic local-shuffle transform of the kind Kallini et al. (2024) call an impossible language (tokens shuffled within fixed windows of 3, same seed for every sentence), applied as a graded dose: to a fraction p = 0.1, 0.25 or 1.0 of sentences, chosen by a hash of the sentence ID. All three doses run at 5 and 50 MB, and p = 0.25 at 500 MB if compute allows, against the same identity control. Sensitivity at a size is shown if some dose has a point estimate between +0.070 and +0.140 and a 95% CI excluding 0. A supported H1b counts as evidence of no 5% word-order cost only where sensitivity is shown (at 500 MB, inferred from 5 and 50 MB unless p = 0.25 runs there); otherwise H1b is reported as a level result of unverified sensitivity. The control’s own slope over log₂(size) is reported beside the verb-final slope; a shrinking control cost does not validate the slope. Parse-noise control (5 and 50 MB): identity text in which the same share of sentences as the verb-final variant’s parser error rate gets a random swap of two constituents; its cost bounds how much of a verb-final effect parser noise could produce. The share is 1 − agreement over all sentences for eng-cf-xov (21.5%; coverage × (1 − agreement on changed) = 20.7% reported beside it); eng-cf-parsenoise changes 21.4% of UD EWT dev sentences. Per-sentence decomposition (secondary, H1b and H4): the effect on test sentences the transform changed versus those it left unchanged; unchanged sentences should show about 0, and the changed-sentence effect is the dose-adjusted estimate. **Capacity arm (secondary, compute-permitting):** verb-final versus identity with an approximately 40M-parameter model at 500 MB (50 MB if Mac Mini time runs short), 1–3 seeds, reported beside the 10M result. The consistent head-final variant is shown beside verb-final in the headline figure. Compute-permitting: a head-final variant without case at 5 and 50 MB, to separate harmony from case.

### H2: The agglutinative–fusional gap vanishes

*Statement:* With content-matched data and byte-level input, agglutinative and fusional languages differ in final surprisal by less than 5%.

- **Data:** Bible arm, tokenizer B (bytes), final checkpoint.
- **Predictor:** morphological type coded from WALS 20A, 21A, 22A and 26A into agglutinative, fusional, isolating, root-and-pattern and other; only agglutinative versus fusional is confirmatory.
- **Model and test:** as H1 (including the writing-system block), with morphological type in place of word order; TOST with bounds ±0.070.
- **Verdict:** as H1.
- **Secondary:** the morphology × tokenizer interaction on runs with both tokenizers. The brief’s “shrinks” claim is supported if the gap under bytes is smaller than under BPE (one-sided, 95% CI). **\[Proposed\]** An exploratory comparison with Goldfish models scored on the same test verses gives an uncontrolled web-data baseline, with a caveat that Goldfish training data may include Bible text; it is repeated leaving out the languages (about 25) whose Goldfish training data likely contain Bible text.

**Power (stated in advance):** 12 of the 13 fusional languages are Indo-European, so with a family random intercept the contrast is close to Indo-European versus the rest. In simulation on the current sample the 90% CI is about \[−0.087, 0.212\], wider than the ±0.070 bounds, so the cross-language H2 is **expected to be inconclusive** whatever the true effect. H2b below carries the causal test. A continuous secondary predictor is registered: grambank\_flexivity (share of Grambank’s 30 Flexivity features, covering allomorphy, stem alternation and suppletion, answered yes; typology/data/features\_coded.csv), fitted in place of morphological type on languages with grambank\_flexivity\_n of at least 10. Nine languages with no Grambank entry (deu, spa, urd, ben, uig, yor, epo, ipk, aii) and those below that threshold drop out of this secondary only.

### H2b: Fusionalizing Turkish does not change final learning (morphology counterfactual)

*Statement:* Merging Turkish agglutinative suffix sequences into portmanteau forms changes final surprisal by less than 5%.

- **Data:** Bible arm, Turkish base, tokenizer A and B, 5 seeds. The transform merges case+number and person+tense suffix sequences into single portmanteau forms through a fixed bijective table (information-preserving), against a Turkish parse-relinearize identity control; parser pinned (Stanza Turkish model, version recorded).
- **Test:** TOST on final log₂ *b*, bounds ±0.070, H4 random structure. Verdict rules as H1. Tokenizer A (BPE) gives the H2b verdict; tokenizer B (bytes) is reported beside it, and if the two verdicts differ the result is described as tokenizer-dependent. Together with English case\_pron this gives a causal morphology contrast in both directions. Secondary variant (registered December 21, 2026): tur-cf-flexive adds flexivity, the property fusional systems are hard for: each noun and verb stem is assigned by a hash of its written stem to one of 3 inflection classes with different ending tables (information-preserving: the class can be read off each output word, so it decodes without a lemma). It is tested and reported like the primary; the byte-length change of both variants is reported. It keeps this status only if the build on the Bible text is lossless (flexive\_lossless = true in cf\_stats.json: no output type with several sources and no surface stem with more than one inflection class, in any split) when the variant text used for training is built; otherwise it is reported as exploratory (lossy), like the other lossy transforms. The December 21 check found it not yet lossless.
- **Order:** built and unit-tested before training, like the other counterfactuals.

### H3: Writing system explains more variance than any grammatical layer

*Statement:* The writing-system block adds more explained variance than the syntax, morphology or pragmatics block.

- **Data:** Bible arm, tokenizer A. Because content is identical, verse effects cancel in language means, so H3 is tested at language level: yₗ = mean over verses and seeds of log₂ *b*.
- **Blocks (fixed before training):**
  - Writing system: log byte premium; script type (alphabet, abugida, abjad, logographic or mixed); space separation (0 for Japanese, Mandarin, Thai and Burmese: fewer than 0.06 spaces per non-space character in the processed training text). Values in typology/data/writing\_system.csv, rules in typology/docs/writing\_system.md, thresholds fixed in src/scdg/writing\_system.py before any result. This same block is the writing-system adjustment in H1 and H2 (max VIF 3.7 on the 49 languages). Registered sensitivity refits for H1, H2 and H3: (a) primary block plus log2 grapheme inventory (letter plus following combining marks, case folded, at least 5 occurrences; max VIF 5.5); (b) a continuous block, log byte premium + log2 grapheme inventory + space separation, in place of script type (3 instead of 6 df, max VIF 2.3). Reported descriptively only: vowel pointing in abjads, and mean UTF-8 bytes per character (r = 0.92 with log2 inventory, so not modelled). The romanized Arabic control (arb-latn) is coded alphabet, because the source Bible is fully vocalized and the romanization writes short vowels as letters.
  - Syntax: WALS 81A, 85A, 90A.
  - Morphology: morphological type; gender or noun-class count (30A); case count (49A).
  - Pragmatics: pro-drop (101A); politeness in pronouns (45A); evidentiality (77A).
- **Model:** yₗ \~ controls + block + (1 | family), fitted by maximum likelihood (ML). ΔR² is the gain in marginal R² (Nakagawa and Schielzeth 2013: R²m = σ²\_fixed / (σ²\_fixed + σ²\_family + σ²\_residual)) over controls + (1 | family), adjusted for the block’s degrees of freedom as 1 − (1 − R²m)(n − 1)/(n − p − 1).
- **Test:** intersection–union test. For each grammatical block g (syntax, morphology, pragmatics), D\_g = ΔR²(writing) − ΔR²(g), with a one-sided 95% bound from a language-level bootstrap (2,000 draws); the two-stage family bootstrap is a sensitivity check, because 17 families (9 singletons; Glottolog families in typology/data/features\_coded.csv, the coding used throughout; the family column of data/bible/selection.csv counts the two creoles as their own family, 18 in all, and is the creole coding sensitivity refit) are too few for a percentile cluster bootstrap.
- **Verdict:** supported if every lower bound of D\_g lies above 0 (an intersection–union test needs no multiplicity correction); refuted if, after Holm correction across the three blocks, some D\_g has its upper bound below 0; inconclusive otherwise.
- **Note:** with 49 languages and 17 families this test has low power. An inconclusive verdict is a likely outcome and will be reported as such.

### H4: Single-feature changes affect speed even when endpoints converge

*Statement:* At least one information-preserving counterfactual transform leaves final surprisal within 5% of its control but changes learning speed.

- **Data:** Bible counterfactual arm, tokenizer A. **\[Proposed\]** 5 seeds per variant instead of 3, since seed noise dominates learning-curve shape and Bible-scale runs take minutes.
- **Control:** for each base language, an *identity* variant: parsed and relinearized in the original order with the same parser and code path.
- **Confirmatory transforms (information-preserving):** clause reorder (SVO, SOV, VSO), head-direction flip, add gender agreement (English), add case marking, lossless romanization of Hindi. **Exploratory (lossy):** pro-drop, IPA transcription, removing gender agreement from Hindi (verb agreement is often the only marker of a subject’s gender, as with first-person or dropped subjects, so removing it deletes information).

  **Validity conditions (linguist review, December 21, 2026):** clause reorder is described as a core S/O/V permutation, and head-direction flip as a partial manipulation (adpositions and relative clauses only; Hindi correlatives reported as unchanged if not transformed). Added case marking is consistent across nominals: the confirmatory case transform is case\_pron (role suffixes on head nouns and on pronouns); case (head nouns only, on top of English pronoun case) is exploratory. Added English gender is artificial noun-class gender with agreement on every auxiliary, copula, verb and predicative adjective. A confirmatory transform that fails these conditions in unit tests moves to exploratory before training, and the move is logged. Parser-agreement threshold (registered December 21, 2026): a word-order or head-direction transform stays confirmatory only if at least 70% of the UD dev sentences it changes come out identical from the predicted and the gold parse (results/counterfactual/ud\_parser\_check.md). On the December 21 checks (UD EWT dev, Stanza 1.15.1, gold tokens; latest run 50716048187) this moves Hindi SVO (63.6%), Hindi VSO (67.6%) and consistent head-final English (64.8%) to exploratory; English SOV (73.9%), English VSO (83.0%), English head-final (77.0%), English gender (82.3%), English case\_pron (84.4%), the SOV + case\_pron cell (70.1%) and Hindi head-initial (80.1%) stay confirmatory. The rule is applied to results/counterfactual/ud\_parser\_check.md as it stands at the prereg-v1 tag. The verb-final H1b variant eng-cf-xov passes narrowly (70.2% on changed sentences, 78.5% over all sentences, 69.4% of sentences changed) and stays primary. The threshold governs confirmatory status only; secondaries below it are reported with their agreement. Coverage and agreement are printed next to each effect. Pro-drop here deletes all personal subject pronouns, an extreme deletion rather than natural discourse pro-drop; IPA is approximate phonemic IPA.
- **Step 1 (convergence):** for each transform, TOST on final log₂ *b* versus identity, bounds ±0.070.
- **Step 2 (speed):** for each transform that passes step 1, test the difference in normalized AUC (§4), computed per verse (the run-level AUC of the mean test curve is used only when per-verse curves are missing), with an LMM: AUC \~ variant + (1 | verse) + (1 | seed) + (1 | variant:seed), where the run-level term (variant:seed) keeps verses from acting as independent replicates of one run; the same random structure is used for the step-1 TOST. Holm correction across the transforms tested. The Holm family is every confirmatory (base language, transform) pair tested against its own identity control, 7 at the tag: English SOV, English VSO, English head-final, English gender, English case\_pron, Hindi head-initial and Hindi romanization. The head-direction flip is one transform per base language (adpositions and relative clauses together, so English head\_final and Hindi head\_initial are one member each); its single-component variants (postpositions, prenominal relatives, prepositions, postnominal relatives) are exploratory. The 2 × 2 cell SOV + case\_pron serves signed prediction 3 and is not a member. Sensitivity (registered): the same step 2 with the AUC integral starting at the 20% checkpoint, because the first checkpoints are dominated by unigram learning, whose cost scales with tokens per verse. Tokens per verse for each variant are reported beside every effect.
- **Verdict:** supported if at least one transform passes both steps, step 2 including the speed SESOI; refuted if every transform passes step 1 and none passes step 2; inconclusive otherwise (including if no transform converges).

**Speed SESOI:** a speed effect counts only if the Holm-adjusted CI of ΔAUC (normalized, §4) lies entirely beyond ±2% of the identity control’s normalized AUC. Significance alone is not enough, because with 5 seeds and thousands of verses a trivial difference is significant. Holm has no exact compatible interval, so the k-th smallest of m p-values gets a CI at level 1 − α/(m − k + 1) (Bonferroni for the smallest).

**Signed predictions (registered; each tested one-sided with the same SESOI):**

1. Core S/O/V permutation of English to SOV, which leaves prepositions and head-initial modifiers in place (an inharmonic order with longer dependencies), learns **slower** than identity (dependency-length minimization; Futrell, Mahowald and Gibson 2015).
2. Consistent head-final English learns **no slower** than core SOV English (harmonic orders are easier).
3. In the 2 × 2 word order × case design, case marking **reduces** the SOV speed cost (negative interaction), as the typological link between verb-final order and case predicts. Because consistent head-final English (64.8%) fails the parser-agreement threshold, prediction 2 is reported as exploratory; predictions 1 and 3 stay confirmatory (the SOV + case\_pron cell passes narrowly, 70.1%).

The main H4 result is the per-transform forest plot of final and speed effects with their intervals; the existence verdict is reported but is secondary to it.

### Multiplicity

H1, H1b, H2, H2b, H3 and H4 are separate claims, each tested once at α = 0.05. Holm correction applies within H4. Secondary analyses are reported with their uncorrected intervals and labelled secondary.

## 6. Decision gate G1–G3 (about February 8, 2027)

The gate decides whether a synthetic corpus is generated; it is computed by a script committed before any gate input exists, and its output is accepted as is. A “ranking” is the order of languages by mean test-set log₂ *b*, averaged over verses (and over seeds where stated).

| Check | Exact computation | Pass threshold | If it fails |
| --- | --- | --- | --- |
| **G1a** Seed stability **\[Proposed split\]** | Spearman’s rho between rankings from each pair of seeds (3 pairs), separately for tokenizer A and B; take the minimum of the 6 values | min rho ≥ 0.90 | Bible arm too noisy: full 50-language synthetic corpus |
| G1b Tokenizer agreement | Spearman’s rho between seed-averaged rankings under A and under B | Reported, not a gate | Finding about tokenization; feeds the BPE-versus-bytes decision |
| **G2** Scale stability | Primary (gate): Spearman’s rho between seed-averaged UN rankings at 5 MB and 500 MB (6 languages, content-identical). Secondary (reported, not a gate): the same on the OpenSubtitles multi-way set (10 languages, looser content match), 5 MB vs S\_max = 15 MB (the largest English-side size all 10 languages reach). The two corpora are never pooled. While the 500 MB tier has seed 0 only, G2 compares seed-0 rankings at 5 MB and 500 MB, reports no seed interval at 500 MB, and is labelled provisional; it is recomputed when seeds 1–2 finish, and if the verdict changes the later one stands and both are reported | rho ≥ 0.80 | Scale changes the answer: synthetic corpus for about 20 languages |
| **G3** Translation noise **\[Proposed redesign\]** | For 8 languages with 2+ eBible translations, train each extra translation (3 seeds, tokenizer A); the 8 and the selection rule are in data/bible/extra\_translations.csv and data/bible/README.md (English, Spanish, Hindi, Tamil, Vietnamese, Swahili, Mandarin, Indonesian). Share = between-translation variance / (between-translation + between-language variance), the language variance taken from the 50-language arm. Both variances are variance components (method of moments): seed noise is removed, and the language component excludes the translation variance that single-translation means carry. The share is reported with its 95% bootstrap CI, since it rests on 8 between-translation contrasts | Share < 0.20 | Translations too noisy: full 50-language synthetic corpus |

**Outcomes (as in the brief):** all pass, no large-scale generation; only G2 fails, synthetic data for about 20 languages, prioritizing verb-final and agglutinative ones; G1a or G3 fails, the full 50-language synthetic corpus.

**Known weaknesses, stated in advance**

- **G1a may be too easy.** Total bits differ a lot between languages, so seed rankings may agree almost perfectly for reasons unrelated to grammar. G1a guards against noise, not against confounds; confounds are handled in §7.
- **G2 has 6 data points.** Spearman’s rho on 6 items takes few values: two adjacent swaps give 0.89 and pass, but one swap of languages two ranks apart gives 0.77 and fails. The bootstrap distribution over seeds is reported beside it. **Decided: the scale arm adds an OpenSubtitles English-pivot multi-way set covering 10 languages (Arabic, Chinese, English, French, Russian, Spanish, Turkish, Persian, Hungarian, Finnish), at 5 MB and S\_max, 3 seeds. The gate itself stays on the UN six because only they are content-identical; the 10-language OpenSubtitles rho (where one distance-2 swap gives 0.95) is reported beside it to show whether a UN failure reflects a real scale effect or the coarseness of n = 6. Caveat: subtitles are often adapted rather than translated line for line, so content matching is looser than in the Bible or UN data; the alignment filter is fixed before training.**
- **Why G3 changed.** The brief measures translation style as a covariate with one translation per language, so style is confounded with language and may barely vary. The redesign measures translation noise directly at a cost of about 24–48 extra Bible-scale runs. The brief’s version (share of variance explained by the style covariate) is still reported.
- **Extra translations change the verse intersection.** The verse set is computed once, over all chosen and extra translations, before training.

**Residualized gate values (reported, not gating):** because G1a and G2 are dominated by orthographic length and will almost surely pass (simulation: 0.99 and 1.00), both are also reported on writing-residualized rankings (residuals of the H3 writing-block model). G3 reports which 8 languages it uses and their edition years.

## 7. Mixed-effects analysis plan

All confirmatory models are linear mixed-effects models (LMMs) on log₂ verse bits, fitted in R with lme4 and lmerTest at pinned versions, with Satterthwaite degrees of freedom. Language-level predictors are judged against about 50 languages, not against the many thousands of verse rows.

**Model structure (Bible arm)**

```latex
\log_2 b_{v,l,s} = \beta_0 + \mathbf{x}_l^\top \boldsymbol\beta + u_v + w_{f(l)} + a_l + c_{l,s} + \varepsilon_{v,l,s}
```

- *v* verse, *l* language, *s* seed, *f(l)* language family. **x**ₗ holds the tested predictor and the controls.
- uᵥ: verse random intercept (some content is harder in every language). w: family random intercept. aₗ: language random intercept, so language predictors are tested against between-language residual variance. cₗ,ₛ: seed-within-language intercept.
- Fitted by restricted maximum likelihood (REML) for coefficient tests; by ML when comparing nested fixed effects (H3).
- **Convergence fallback, in this order:** change optimizer (bobyqa, then Nelder–Mead); then drop cₗ,ₛ; then drop w and add family as fixed effects. The model actually used is reported.

**Controls (confirmatory models)**

| Control | Why it is allowed | Arm |
| --- | --- | --- |
| Translation style (literal, meaning-based, mixed) | Set by translators, not by the language’s grammar | Bible |
| Generation fluency, faithfulness and naturalness scores | Measures generator quality per language | Synthetic only |

**\[Proposed\] Excluded from confirmatory controls, kept as exploratory mediators:** tokens per verse, vocabulary size actually used, TTR. Each is a downstream result of morphology and script, so adjusting for them would remove the effects H2 and H3 measure. Byte premium is a writing-system predictor (H3), never a control.

**Registered secondary outcomes (reported beside every H1–H3 result):**

- **Compression baseline:** two Kneser–Ney-smoothed 5-gram models per language, trained on the same training books and scored on the same test verses: a character 5-gram (unseen characters escaped at 8 bits per UTF-8 byte; scdg.ngram --unit char) and a byte 5-gram. The byte model is not script-neutral (in 3-byte scripts it sees under 2 characters of context; on the same Uyghur text it gives 517 bits per verse in Arabic script against 365 in Latin), so the character model is the one used for the refit. Reported: Spearman’s rho between each baseline’s ranking and the neural ranking, and H1–H3 refit on neural bits minus character-baseline bits. If the neural ranking matches the n-gram ranking, the paper says so.
- **Dev-best checkpoint:** test bits at the checkpoint with the lowest dev-book bits for each run, so a language that has started to overfit at the final epoch is not penalized.
- **Edition age:** H1–H3 refit without editions published before 1950 (translation year is unbalanced across the H1 contrast).
- **Circular byte premiums:** H3 refit without the 6 languages whose byte premium was computed from the Bible text itself (jav, quy, gug, quc, ipk, aii).

**Wording:** the corpora are *content-parallel* (same source content, different translations of different ages and styles), not strictly content-identical; Thai is translated from the English KJV.

**Feature coding:** every typological feature comes from typology/data/features\_coded.csv (rules in typology/docs/coding\_rules.md), fixed at the prereg-v1 tag. H2 uses its morph\_type\_prereg column (hand-coded and cross-checked against WALS 20A, 21A, 22A, 26A); “other” means polysynthetic (Iñupiaq only). Alternative codings from the second linguist review are in the \*\_alt columns and drive the sensitivity refits. Gender and case enter H3 as present or absent, because exact counts are missing for several languages. A feature still missing at the tag gets a “not coded” level so no language is dropped; a sensitivity analysis excluding those languages is reported.

**Collinearity:** variance inflation factors (VIF) are reported for every multi-predictor model. If the VIF of the tested term exceeds 5, the result is still reported, with the note that the data cannot separate it from its correlates; causal claims rest only on the counterfactual arm.

**Robustness checks (registered, not confirmatory)**

1. Wild cluster bootstrap at family level (Rademacher weights, 2,000 draws) for the H1 and H2 coefficients, and the two-stage cluster bootstrap (families, then languages within families) for H3, because percentile cluster bootstraps under-cover with 17 families. Singular fits: if an LMM fit is singular (lme4 isSingular), it is refitted without the family term, the verdict comes from the refit, and both fits are reported.
2. Leave-one-family-out refits; a result driven by one family is flagged.
3. The same models on tokenizer B (for H1, H3) and A (for H2).
4. Dropping every language marked high-risk in data/bible/selection.csv: Greek, Korean, Javanese, Malagasy, Māori, Zulu and Guarani (archaic, regional or unidentified editions).
5. H2 rerun without the 8 languages whose morphological type is coded with low confidence in typology/data/features\_coded.csv (Bengali, Odia, Persian, Burmese, Hausa, Igbo, Dholuo, Guarani).

**Paired comparisons (exploratory):**

| Pair | Status | What it isolates | Named confounds |
| --- | --- | --- | --- |
| Uyghur Arabic script (uigara) vs the same translation in Latin script (uiglat), verse for verse | Controlled, primary script pair | Script only | None beyond script |
| Arabic vs romanized-Arabic counterfactual | Controlled, secondary script pair | Script, with Semitic grammar fixed | Romanization scheme is synthetic |
| Hindi (Devanagari) vs Urdu (Perso-Arabic) | Near-matched | Script | Different translations; lexical differences |
| Turkish vs Azerbaijani | Closely related, near-matched | Small grammatical and orthographic differences | Dialect, Persian-influenced syntax, translation |
| Hindi vs Bengali | Gender pair | Grammatical gender | Script; case system; alignment (Hindi split-ergative in the perfective, Bengali nominative-accusative); Bengali numeral classifiers |
| Arabic, Hebrew, Assyrian Neo-Aramaic | Descriptive only | Semitic grammar across three scripts | Different translations and varieties |
| Haitian Creole vs Tok Pisin | Descriptive only | French- vs English-lexifier creoles | Different grammars |

Supplementary counterfactual: tone-stripped Vietnamese (written tone). Tone enters the models as a covariate; there is no controlled tone pair.

**Coding sensitivity analyses (registered, from two linguist reviews that disagreed):** H1–H3 are refit once per alternative coding, each changed alone: creoles (Haitian Creole, Tok Pisin) as their own family instead of Glottolog Indo-European; vocalized Syriac as alphabet instead of abjad; Burmese case as none. A result whose verdict changes under any of these is reported as coding-sensitive. Alignment is not in any H1–H3 block, so the alternative alignment codings (Igbo nominative-accusative; Assyrian Neo-Aramaic nominative-accusative instead of split) apply only to exploratory analyses.

**Exploratory analyses (labelled as such):** learning-curve figures coloured by word order and by morphological type; mediation through tokens per verse; dominance analysis of the four blocks; individual WALS features; UN-arm scale trends; Llama-style and 30M-scale robustness; RQ4 engineered variant and the content-spec “language”; compute-normalized comparisons.

**RQ4 (exploratory but fixed in advance):** the feature-selection rule, candidate transforms, fixed comparison variants and analysis in `counterfactual/RQ4.md` (repository PR 8) are part of this registration; the file’s commit hash is recorded at the `prereg-v1` tag. Selection uses only a **dev split** of held-out Bible books that is disjoint from the test books; every reported RQ4 number comes from the test books. The dev books are named in the data split before training; besides RQ4 selection they are used only to pick each run’s dev-best checkpoint, never as an outcome. RQ4 results are labelled exploratory however they come out.

## 8. Exclusions, deviations and timestamping

Exclusion rules are fixed now so that no language or run can be dropped after its result is seen.

**Exclusions**

- **Language swap (before training only):** a language without a permissively licensed eBible translation, or whose translation covers under 90% of the verse intersection, is replaced by a language with an open text, chosen to keep the Indo-European cap of 15 and to add family or typological diversity. Every swap and its reason is recorded in data/bible/selection.csv, which is the authoritative language list at the prereg-v1 tag.
- **Failed run:** a run whose training loss is not finite, or whose final test surprisal is above its own first checkpoint, is rerun once with the next unused seed (3, 4, …). If the rerun also fails, the language is reported as failed and kept in tables, not silently dropped.
- **No outlier removal** on verse or language values. Influence is examined only in the registered robustness checks.

**Deviations:** any change after timestamping goes into a dated deviations log in the repository, with the reason and whether it happened before or after the affected results were seen. The paper reports every deviation.

**Timestamping (decided: git tag)**

| Option | What it gives | Anonymity for NeurIPS review |
| --- | --- | --- |
| Git tag on a signed commit in the project repository | Free, immediate, tied to the code | Repository is private until release; reviewers see it only via the anonymous mirror, where commit dates can be shown |
| **\[Recommended\]** Git tag plus an OSF (Open Science Framework) registration under embargo | Third-party timestamp that reviewers trust more than git dates | OSF supports [anonymized view-only links for embargoed registrations](https://help.osf.io/article/643-leveraging-view-only-links-for-private-projects-and-embargoed-preregistrations-on-osf), which hide contributor names |

Either way, the registered file is `prereg/PREREGISTRATION.md` in the repository, frozen at the tag `prereg-v1`, with the SHA-256 hash of the file recorded in the tag message.

**Freeze checklist (all before any held-out book is scored)**

- [ ] Somesh approves this text and the three open decisions
- [ ] FREEZE values in §3 filled from the hyperparameter pilot
- [ ] Language list, translation IDs and WALS/Grambank codebook appended
- [ ] Gate script and analysis scripts committed and hashed
- [ ] Tag `prereg-v1` pushed

Also before or at the tag: archive the tagged commit in Software Heritage as a third-party timestamp (a git tag alone can be moved) and cite its identifier; list in the paper every run made before the tag (pilots on English, Turkish and Mandarin training books) with the statement that no test book was scored.

**Sources:** project brief (December 20, 2026); [OSF help: view-only links for embargoed preregistrations](https://help.osf.io/article/643-leveraging-view-only-links-for-private-projects-and-embargoed-preregistrations-on-osf); [Arzt, Hanbury and Blevins 2026](https://arxiv.org/pdf/2608.15129); [Mielke et al. 2019](https://aclanthology.org/P19-1491/); [Arnett, Chang and Bergen 2024](https://arxiv.org/abs/2403.00686); [Mayer Martins et al. 2026](https://aclanthology.org/2026.acl-long.1510.pdf); [eBible corpus](https://github.com/BibleNLP/ebible).
