# The paper's story under the most likely combinations of outcomes

The registered design and the internal review (paper/REVIEW.md §2) both put the paper's
contribution in its causal arms: H1b (does a fixed word-order change cost more as data grows 100×,
with content and model fixed?) and the effect sizes of single-feature edits (H2b, H4). The
49-language Bible arm (H1, H2, H3) is the descriptive backdrop. So the story branches mainly on
H1b and its positive control; the other results change the supporting paragraphs, not the spine.

What the registration and simulations already make likely, whatever happens to H1b:

- **Gate:** all pass (simulated G1a ρ ≈ 0.99, G2 ρ ≈ 1.00), so no synthetic arm; it gets one
  paragraph as a pre-registered contingency that was not triggered.
- **H1 and H2:** inconclusive and labelled low-powered if the writing-adjusted residual standard
  deviation (SD) exceeds 0.07; H2 is registered as expected-inconclusive.
- **H3:** supported or inconclusive, with writing system explaining a large share of the spread.
- **H4:** inconclusive or supported, with the per-transform forest plot as the result.

Abbreviations: SOV, subject–object–verb; SVO, subject–verb–object; MB, megabytes of English-side
text; UN, United Nations Parallel Corpus; CI, confidence interval; AUC, normalized area under the
learning curve; SESOI, smallest effect size of interest (±5%).

The four combinations below are the ones the evidence makes most plausible. Their order is not a
probability ranking: whether word order costs more at scale is the open question the paper exists
to answer, and Arzt et al. (2026) predict story B.

---

## Story A — "At fixed content, word order does not explain the scale gap"

**Outcomes.** H1b supported at 5, 50 and 500 MB with the positive control passing (shuffle cost
above +5% at 500 MB) and a slope near 0; H1 inconclusive or supported; H2 inconclusive; H2b
supported; H3 supported; H4 refuted or inconclusive (few or no speed effects); gates pass.

**One-line story.** When content and model size are held fixed, reordering English to SOV costs
under 5% from 5 to 500 MB, although the same pipeline detects a large cost for scrambled order; so
the SOV penalty that grows with data across natural languages is not caused by clause order alone.
Across 49 languages, writing system accounts for more of the spread than grammar.

**Title options.** "Same Content, Different Grammar: Word Order Does Not Explain the Growing SOV
Penalty at Fixed Content"; "Holding Content Fixed: Grammar Costs Small Language Models Little Up to
500 MB".

**Abstract arc.** (1) Prior claim: SOV languages get ~10% harder than SVO from 5 MB to 1 GB (Arzt
et al.), but languages differ in data. (2) Method: same content, one feature changed, identity and
scrambled-order controls, pre-registered equivalence margins. (3) H1b result with intervals at each
size, and the positive control. (4) H2b and H4 in one sentence: single edits to morphology, case,
gender and script change final quality by under 5% ⟨except …⟩. (5) Backdrop: across 49 languages,
writing system explains ⟨r2⟩ of the spread; cross-language word-order and morphology tests are
inconclusive because these features are entangled with script and family. (6) Release.

**Figure 1.** SOV − identity (percent) against data size, with the ±5% band, the shuffle control
rising above it, the head-final secondary, and Arzt et al.'s four natural-language ratios on the
same axis.

**Contributions.**
1. A controlled scale test: the first estimate of a word-order effect across a 100× data range
   with content and model fixed, with a manipulation check showing the test can detect order
   effects.
2. Effect sizes for single-feature edits at fixed content (forest plot), with equivalence margins.
3. A pre-registered, content-parallel 49-language comparison showing how far script and text length
   account for cross-language differences, and why natural samples cannot identify word-order or
   morphology effects.

**Discussion.** What else could produce the natural-language gap (data amount and quality, the
features natural SOV languages bundle with verb-final order, tokenizer effects); why a fixed 10M
model may differ from Arzt's 125M models (capacity arm result); RQ4 in one exploratory paragraph.

**Claims to avoid.** "Grammar does not matter"; "Arzt et al. are wrong"; anything beyond 500 MB or
~10M parameters unless the capacity arm agrees. If the capacity arm shows a cost at 40M, the title
must not claim a general null; switch to story D's framing for that part.

**Reviewer risk.** "A null at 10M parameters is expected." Answer with the positive control and the
capacity arm; without the capacity arm, say so in the limitations.

---

## Story B — "Word order causes a cost that grows with data, even at fixed content"

**Outcomes.** H1b refuted with a positive slope (cost inside ±5% at 5 MB, outside by 500 MB);
positive control passes; head-final secondary smaller than or similar to core SOV; H1 inconclusive
or refuted; H2 inconclusive; H2b either; H3 supported; H4 supported (SOV slower, prediction 1) or
inconclusive; gates pass.

**One-line story.** With content and model fixed, an SOV order that costs nothing at 5 MB costs
⟨pct⟩ at 500 MB: word order itself can produce the growing SOV penalty seen across natural
languages, which small-data studies would miss.

**Title options.** "Word Order Costs Grow With Data, Even at Fixed Content"; "Same Content,
Different Grammar: A Controlled Test of the SOV Penalty Across Scale".

**Abstract arc.** (1) Prior claim and its confound. (2) Method. (3) H1b: cost at each size with CIs
and the slope; positive control; head-final variant. (4) Consequence: conclusions about grammar from
corpora of a few MB do not transfer to larger ones (tie in G2 if it fails). (5) Bible edits: which
features act on speed versus endpoint (H4 prediction 1 if confirmed links the two arms). (6)
Backdrop: writing system dominates the 49-language spread at ~1 MB, consistent with Arzt et al.'s
no-gap result at 5 MB. (7) Release.

**Figure 1.** Same as story A; here the SOV markers leave the band as size grows and track the
Arzt et al. points.

**Contributions.** (1) Causal evidence that word order contributes to the scale-dependent SOV
penalty, with its size per doubling of data; (2) evidence that small-data nulls (including our own
Bible arm) do not license claims about larger scales; (3) the single-feature forest plot; (4) the
content-parallel backdrop.

**Discussion.** Why the cost would appear only with more data (models first learn local statistics
that both orders share; dependency length matters once longer-range structure is learned —
interpretation); whether the head-final variant's cost is smaller (harmony); how much of Arzt et
al.'s gap the controlled cost accounts for (descriptive comparison only, different models and
metrics).

**Claims to avoid.** "SOV languages are harder" (core permutation of English, not a natural SOV
language); "the whole gap is word order". If the 500 MB result is still single-seed, every
sentence about 500 MB says "provisional".

**Reviewer risk.** "Relinearized English is unnatural; the cost may come from the inharmonic
combination." The head-final secondary answers this; if it shows no cost, narrow the claim to
inharmonic SOV and make that the finding (it is then a dependency-length result).

---

## Story C — "No cost up to 50 MB; the 500 MB answer is pending" (likely for arXiv v1)

**Outcomes.** H1b inconclusive and provisional because 500 MB has one seed and the run-level SD is
above ~0.02; 5 and 50 MB inside the bounds; positive control passes; the rest as in story A.
This is the likeliest state on the arXiv v1 timeline, because seeds 1–2 at 500 MB come later.

**One-line story.** With content and model fixed, an SOV order costs under 5% at 5 and 50 MB,
covering the 5 → 100 MB range where Arzt et al. see the gap open; the 500 MB estimate is
⟨pct⟩ and not yet decisive.

**Title options.** Keep the project title: "Same Content, Different Grammar: Controlled Estimates of
Grammar's Cost for Small Language Models".

**Abstract arc.** As story A, with the H1b sentence split: decided at 5 and 50 MB, provisional at
500 MB with its estimate and interval and a statement that the verdict will be updated. Lead the
contributions with the design and the single-feature effect sizes (H2b, H4), since those are final.

**Figure 1.** Same figure; the 500 MB markers drawn hollow and labelled "1 seed, provisional".

**Contributions.** (1) The controlled scale design and its pre-registration, with results to 50 MB;
(2) single-feature effect sizes (final); (3) the content-parallel backdrop and the identification
argument.

**Discussion.** State plainly what the 500 MB seeds will decide and which story (A or B) each
outcome leads to. Do not lean toward either.

**Claims to avoid.** Any claim at 500 MB beyond the point estimate and interval. Do not round an
inconclusive 500 MB result into "no growth".

**Reviewer risk.** "Incomplete." Acceptable for arXiv v1; for NeurIPS the 3-seed verdict is
required (registered).

---

## Story D — "Small models barely use word order, so small-model word-order nulls are uninformative"

**Outcomes.** H1b supported, but the positive control fails (scrambled order costs less than a
clearly-above-5% amount at 500 MB), so H1b is uninformative as registered; capacity arm (40M) shows
⟨a shuffle cost / an SOV cost⟩ that the 10M model lacks; H4 refuted or inconclusive; H3 supported.

**One-line story.** At ~10M parameters, models trained on up to 500 MB are insensitive even to
scrambled word order, so word-order nulls from small models (including ours) say little; the
⟨40M⟩ capacity arm shows where sensitivity appears.

**Title options.** "Small Language Models Barely Use Word Order: A Controlled Test Across Scale".

**Abstract arc.** (1) Prior claim and confound. (2) Controlled design with a manipulation check.
(3) The check fails at 10M: shuffled order costs ⟨pct_shuf⟩. (4) Capacity arm result. (5)
Consequence for interpreting small-model typology studies, including our Bible arm and H4. (6)
Backdrop as before.

**Figure 1.** Shuffle and SOV costs against size for 10M and 40M models.

**Contributions.** A measurement result (sensitivity of small models to order) and a caution for
the literature; the registered results reported as uninformative where the rule says so.

**Claims to avoid.** Any statement that SOV has no cost. The capacity arm is a secondary with 1–3
seeds; describe it, do not give it a verdict.

**Reviewer risk.** "So what did you learn about grammar?" The honest answer is the measurement
limit; this is a weaker paper and would benefit from more capacity-arm runs before NeurIPS.

---

## Modifiers that change any story

| If | Then |
| --- | --- |
| H1 refuted (SOV languages harder across 49) while H1b is supported | Add to story A as a second finding: "the cross-language SOV gap exists on content-parallel text but is not caused by clause order", pointing to features natural SOV languages bundle with verb-final order. Do not headline H1 alone (correlational, ~7 alphabetic SOV languages). |
| H2b refuted | Morphology becomes a second causal headline: "packaging the same meanings as fused endings costs ⟨pct⟩". Move it into the abstract's results sentences. |
| H4 supported with a clear speed effect | Add "grammar can act on speed rather than endpoint" to the contributions; Figure 2 is the forest plot. |
| H3 refuted | The backdrop changes: a grammatical block beats script. Report as surprising and check family and 5-gram refits before any abstract sentence. |
| G1a or G3 fails | The cross-language arm carries a translation-noise or seed-noise caveat in the abstract; the causal arms are unaffected. The synthetic corpus becomes registered future work. |
| G2 fails (and OpenSubtitles agrees) | Supports story B's "small-data conclusions do not transfer"; in story A it becomes a separate finding about languages rather than word order. |
