# Where the word-order cost sits: per-verse counterfactual cost (registered split + exploratory mechanism)

> **Two parts, kept apart.** Part 1 is the **registered secondary** per-sentence decomposition (prereg §5,
> H1b and H4: effect on test items the transform changed versus those it left unchanged), applied here to the
> Bible counterfactual arm. Part 2 is **exploratory, not registered**: a regression of per-verse cost on the
> change in dependency length and on a second-parser disagreement flag. Provisional: Bible counterfactual
> runs on main (Dec 22, 2026), BPE, final checkpoint, English SOV, VSO and postpositions with 5 seeds,
> prenominal relative clauses with 4; identity control 5 seeds. No training.

Reproduce:

```bash
# which test verses each variant changed, dependency length, second parse (Stanza 1.15.1, ~10 min; needs HF)
python scripts/cf_verse_flags.py --alt-package gum --out results/counterfactual/bible_eng_test_verse_flags.tsv
# or the "Counterfactual verse flags" workflow. Then (seconds, results/ only):
python scripts/cf_per_verse_cost.py --out results/counterfactual/per_verse_cost
```

The flags rebuild the test text with the same parser, renderer and transforms as the counterfactual build. The
UTF-8 bytes of every rendered test verse match the `bytes` scored in every run's `verse_bits.tsv` (identity,
sov, vso, postpositions, relcl\_pre: 0 mismatches over 673 verses), so the flags describe the text the models
were scored on. Outputs: `results/counterfactual/per_verse_cost/{report.md,summary.json,verses.csv}`,
figure `paper/figures/fig_cf_per_verse.{pdf,png}`.

A verse counts as *changed* if its rendered text differs from the identity render (the build's
`lines_changed_vs_identity` rule). Verses hold several clauses, so coverage per verse is high: 92% for SOV,
94% VSO, 92% postpositions, 52% prenominal relatives (59%, 61%, 49% and 10% per *sentence* on UD EWT dev).

## Part 1: registered decomposition (secondary)

Outcome: log2 bits per test verse, variant minus identity. Each run is reduced to its mean over changed and
over unchanged verses; Welch 95% interval over runs. With identical verses on both sides, this is the
run-level reduction of the registered (1|verse) + (1|seed) + (1|variant:seed) model.

| transform | changed verses | all verses | changed | unchanged | changed − unchanged |
|---|---|---|---|---|---|
| SOV (core S/O/V) | 621 (92%) | +0.039 [+0.034, +0.044] | **+0.043** [+0.038, +0.047] | −0.006 [−0.022, +0.010] | +0.049 [+0.033, +0.065] |
| VSO | 630 (94%) | +0.022 [+0.018, +0.026] | **+0.024** [+0.019, +0.029] | −0.006 [−0.026, +0.015] | +0.030 [+0.005, +0.054] |
| postpositions | 619 (92%) | +0.034 [+0.030, +0.038] | **+0.035** [+0.031, +0.039] | +0.015 [+0.006, +0.025] | +0.020 [+0.011, +0.029] |
| relcl\_pre | 353 (52%) | +0.018 [+0.015, +0.022] | **+0.034** [+0.030, +0.037] | +0.001 [−0.006, +0.008] | +0.033 [+0.024, +0.041] |

- **The cost sits in the verses the transform touched.** Unchanged verses show about 0 for SOV, VSO and
  relative clauses, as the registration expects. The cleanest case is relcl\_pre, which leaves half the verses
  alone: +0.034 on changed verses, +0.001 on unchanged ones, so its small overall effect (+0.018) is a dose
  effect of low coverage, not a smaller per-verse cost.
- **Postpositions are the exception:** unchanged verses also cost +0.015. Part of that transform's cost spills
  over to text it did not edit (a retrained tokenizer and a model trained on postpositional English).
- The SOV and VSO unchanged sets are small (52 and 43 verses), hence the wide intervals.
- On changed verses every transform costs 1.7–3.0% (×100 log2 ≈ %), within the ±0.070 SESOI and clearly
  different from 0.

## Part 2: what tracks the per-verse cost (exploratory)

Per-verse cost = seed-mean log2 bits of the variant minus that of identity. Among changed verses it is a
reliable signal: split-half (even vs odd seeds) r = 0.78 SOV, 0.77 VSO, 0.65 postpositions, 0.56 relcl\_pre
(Spearman-Brown reliability of the 5-seed mean 0.72–0.88). About 30–40% of changed verses get *cheaper*.

Predictors, on changed verses:
- **Δ dependency length per word**: total dependency length after minus before the transform (Futrell,
  Mahowald and Gibson 2015; root and punctuation arcs excluded), divided by words.
- **Parse-sensitive**: the variant's output differs when the verse is parsed with Stanza's GUM English
  model instead of the default model. This is a per-verse proxy for parse noise. There is no gold parse for
  the Bible, and verses on which both parsers make the same error still count as stable.
- log2 words (length).

OLS with a verse bootstrap (2,000 draws):

| transform | mean Δ DL/word | r(cost, Δ DL) | Δ DL coef [95%] | parse-sensitive − stable (n sensitive) | R² (share of reliable variance) | cost at Δ DL = 0, parse-stable |
|---|---|---|---|---|---|---|
| SOV | +0.34 | +0.15 | +0.025 [+0.012, +0.040] | +0.011 (162) | 0.028 (3%) | **+0.031** [+0.022, +0.040] |
| VSO | +0.03 | +0.10 | +0.028 [−0.008, +0.066] | +0.023 (139) | 0.020 (2%) | **+0.018** [+0.010, +0.026] |
| postpositions | +0.02 | +0.20 | +0.048 [+0.027, +0.067] | +0.021 (134) | 0.048 (6%) | **+0.030** [+0.024, +0.037] |
| relcl\_pre | +0.40 | +0.20 | +0.026 [+0.012, +0.041] | +0.014 (65) | 0.078 (11%) | **+0.021** [+0.012, +0.030] |

Pooled over the four transforms (transform fixed effects, n = 2,223 verse × transform, bootstrap over verses):
Δ DL per word **+0.028** [+0.018, +0.039] log2 per unit; parse-sensitive **+0.017** [+0.007, +0.026];
log2 words −0.007 [−0.014, +0.000].

Reading:
1. **The dependency-length prediction holds in direction.** Within every transform, verses whose dependencies
   got longer cost more (pooled +0.028 log2 per extra word of dependency length per word). That is the
   per-verse version of the DLM prediction behind H4 signed prediction 1.
2. **Parse noise adds cost.** Verses where a second parser changes the output cost about 0.01–0.02 more.
   That supports part of the stress test's "edit or parse noise" reading (P0 item 2).
3. **Neither explains most of the cost.** Together they explain 2–11% of the *reliable* per-verse variance.
   A parse-stable changed verse with no change in dependency length still costs +0.018 to +0.031. VSO adds
   almost no dependency length on average (+0.03 per word), yet costs +0.024. Most of the cost is a cost of
   any relinearization of English that the measured mechanisms do not capture. Candidates are the departure
   from the frozen English-tuned recipe and tokenizer statistics, or local n-gram disruption.
   This analysis does not separate them.

## Limits

- Exploratory. The regression was not registered, and the flags come from a second parse the registration
  does not mention. Dependency length is measured on the predicted parse, so a parse error can inflate Δ DL.
- English Bible only, ~1 MB scale. The UN H1b arm's registered parse-noise control and per-sentence split are
  the confirmatory complement.
- The relcl\_pre numbers use 4 seeds (the 5th was not yet on main).
