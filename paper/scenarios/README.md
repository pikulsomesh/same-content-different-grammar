# Pre-written results for every registered outcome

This folder holds, for every pre-registered hypothesis and gate check, the results paragraph, the
abstract sentence and the headline claim for each verdict it can reach: supported, refuted and
inconclusive (pass or fail for gate checks). It was written on December 21, 2026, before any
held-out book or UN test document was scored, from `prereg/PREREGISTRATION.md` (v0 with the
pre-freeze changes in `prereg/DEVIATIONS.md`), `analysis/power-simulation.md` and
`docs/statistical-review.md`.

Writing the text before the results exist has two uses. It fixes, in advance, what each verdict
allows the paper to say, so the wording cannot drift toward the result. And it shows which
outcomes leave the paper with a story, so weak spots can be fixed before the runs finish.

**These files are not paper text.** The paper's sections (`paper/sections/`) are written by the
paper-drafting thread. When results arrive, it copies the paragraph that matches the verdict the
analysis script returns, fills the placeholders and deletes the others. A paragraph is never edited
to fit a verdict it was not written for.

## Files

| File | Covers |
| --- | --- |
| [gates.md](gates.md) | G1a, G1b, G2, G3 and the gate outcome |
| [h1b.md](h1b.md) | H1b scale counterfactual, its positive control, the head-final secondary and the 40M capacity arm |
| [h1.md](h1.md) | H1 word order across 49 languages |
| [h2.md](h2.md) | H2 agglutinative versus fusional, and the bytes-versus-BPE "shrinks" secondary |
| [h2b.md](h2b.md) | H2b Turkish fusionalize counterfactual |
| [h3.md](h3.md) | H3 writing system versus grammar |
| [h4.md](h4.md) | H4 speed versus endpoint, and its three signed predictions |
| [stories.md](stories.md) | The paper's overall story for the four most likely combinations of outcomes |

## Conventions

- **Placeholders** are in angle brackets: `⟨est⟩` is a point estimate on the log₂ scale, `⟨pct⟩`
  the same as a percent (100 × (2^est − 1)), `⟨lo, hi⟩` an interval. Every placeholder is filled
  from `results/` by the analysis scripts, never typed by hand.
- **Verdict rules** are the registered ones (prereg §5): for equivalence hypotheses, *supported*
  if the 90% confidence interval (CI) lies inside ±0.070 log₂ bits; *refuted* if the 95% CI excludes
  0 and the point estimate lies outside ±0.070; *inconclusive* otherwise.
- **Exploratory** results are labelled "(exploratory)" in every sentence that reports one, and
  never get a verdict.
- **Wording that no verdict licenses**, whatever the result: "content-identical" (say
  "content-parallel"), "grammar does not matter" (say "within ±5% at this scale and model size"),
  "language X is harder to learn" without "for these models on this text", and any causal claim
  from the 49-language comparison (only the counterfactual arms are causal).
- **Abbreviations** are spelled out at first use in each file, so any paragraph can be lifted on its
  own. The list below collects them.

## Abbreviations

| Term | Meaning |
| --- | --- |
| AUC | Area under the learning curve (mean test surprisal against share of training), divided by the run's final surprisal; "normalized AUC" |
| BPE | Byte-pair encoding, a subword tokenizer (tokenizer A, byte-level BPE with 4,096 tokens) |
| CI | Confidence interval |
| G1a, G1b, G2, G3 | Decision-gate checks: seed stability, tokenizer agreement (reported only), scale stability, translation noise |
| GPT-2 | Generative Pre-trained Transformer 2, the decoder-only architecture trained here |
| H1, H1b, H2, H2b, H3, H4 | The pre-registered hypotheses |
| LMM | Linear mixed-effects model |
| MB | Megabyte (10⁶ bytes of English-side UTF-8 text) |
| R² | Share of variance explained (marginal R², adjusted for the block's degrees of freedom, in H3) |
| SD | Standard deviation |
| SESOI | Smallest effect size of interest: ±0.070 log₂ bits, about ±5% |
| SOV, SVO | Subject–object–verb, subject–verb–object dominant word order |
| TOST | Two one-sided tests, the equivalence test used for H1, H1b, H2, H2b and H4 step 1 |
| UN | United Nations Parallel Corpus |
| WALS | World Atlas of Language Structures |

## Which verdicts are reachable

The registered power simulation (`analysis/power-simulation.md`; 49 languages, 17 families,
500 draws per cell) covers H1 and H2. For the counterfactual tests (H1b, H2b, H4 step 1) there is no
registered simulation; the table further down is an analytic approximation computed for this folder.

| Test | Supported (or pass) | Refuted (or fail) | Inconclusive | Basis |
| --- | --- | --- | --- | --- |
| G1a | Near certain (simulated ρ 0.99) | Only if runs are broken or extremely noisy | — | prereg §6, REVIEW M3 |
| G2 | Very likely (simulated ρ 1.00), provisional while 500 MB has one seed | Reachable: one swap of two languages two ranks apart gives ρ 0.77 | — | prereg §6 |
| G3 | Likely | Reachable if translations differ a lot | — | no simulation |
| H1 | Likely only if the writing-adjusted residual SD ≤ 0.05 (P = 0.86–1.00 at zero effect); a coin toss at 0.07 (0.37–0.50); ≤ 0.09 at 0.10 | 0.15–0.52 when the true effect sits exactly at the SESOI; higher for larger effects | **Most likely** if the residual SD exceeds 0.07 (then labelled low-powered) | power simulation |
| H1b | Reachable if run-to-run SD ≲ 0.03 (3 seeds) and ≲ 0.02 at the one-seed 500 MB tier | Reachable at any size where the effect is ≥ 5% | Likely at 500 MB while it has one seed and run SD > 0.02 | analytic table below |
| H2 | Only at residual SD ≤ 0.05 (P = 0.61–0.98) | 0.10–0.51 at the SESOI | **Expected** (prereg §5 says so; simulated 90% CI about [−0.087, 0.212]) | power simulation |
| H2b | Reachable if run SD ≲ 0.04 (5 seeds) | Reachable if fusionalizing costs ≥ 5% | If run SD > 0.05 or the effect sits near 5% | analytic table below |
| H3 | Plausible: byte premium is expected to dominate (supported in the simulated pipeline) | Unlikely: needs a grammar block to beat writing with a CI below 0 | Registered as a likely outcome (low power at 49 languages) | prereg §5 H3 |
| H4 | Needs one transform with a speed effect beyond the 2% speed SESOI after Holm; null rejection rate 0.06 in the statistical review | Needs every confirmatory transform to converge at the endpoint and none to change speed | **Likely** if any transform moves the endpoint by more than 5% and none shows a speed effect | statistical review |

**Counterfactual tests: half-width of the 90% CI for a variant-minus-identity difference** (run-level
SD σ, n seeds per variant, SE = σ·√(2/n), t with 2n − 2 degrees of freedom; the one-seed 500 MB
row borrows variance from the 5 and 50 MB tiers, SE ≈ σ·√2 with about 8 degrees of freedom).
Supported needs |estimate| + half-width < 0.070.

| Run-level SD σ | 3 seeds (H1b, 5 and 50 MB) | 5 seeds (H2b, H4) | 1 seed (H1b, 500 MB, provisional) |
| --- | --- | --- | --- |
| 0.005 | 0.009 | 0.006 | 0.013 |
| 0.01 | 0.017 | 0.012 | 0.026 |
| 0.02 | 0.035 | 0.024 | 0.053 |
| 0.03 | 0.052 | 0.035 | 0.079 |
| 0.04 | 0.070 | 0.047 | 0.105 |
| 0.05 | 0.087 | 0.059 | 0.132 |

The power simulation assumes a seed SD of 0.01 and the H4 null check in the statistical review
assumes 0.05, so the realistic range spans "every verdict reachable" to "supported unreachable with
3 seeds". The run-level SD from the first 5 and 50 MB runs settles this; report it beside H1b.

## Open points found while writing

1. **H2b with two tokenizers.** The registration runs H2b on tokenizers A and B with "verdict rules
   as H1" but does not say how two verdicts combine. h2b.md treats BPE (tokenizer A) as primary, as
   in H1, and reports bytes beside it; if the two disagree the result is described as
   tokenizer-dependent. This should be stated in the pre-registration before the tag.
2. **H1b refuted has three shapes** (cost growing with size, a flat cost, a cost shrinking with
   size). The verdict does not distinguish them; the registered slope over log₂ size does. Only the
   growing shape supports Arzt et al.'s account, so h1b.md writes the three separately.
3. **H1b supported but the positive control fails** is registered as "uninformative", a fourth
   outcome beside the three verdicts. h1b.md writes it out.
