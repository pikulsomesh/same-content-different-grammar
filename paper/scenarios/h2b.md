# H2b: fusionalizing Turkish — pre-written results

**Registered test (prereg §5 H2b).** Turkish Bible, tokenizers A (byte-level BPE, byte-pair
encoding) and B (raw bytes), 5 seeds. The transform replaces each Turkish noun suffix chain
(number + possessive + case) and finite-verb chain (tense/aspect/mood + copula + person) with one
invented consonant–vowel–consonant ending through a fixed one-to-one table, so the text can be
mapped back exactly (information-preserving). Compared with a Turkish parse-and-relinearize
identity control. TOST (two one-sided tests) on final log₂ bits, bounds ±0.070 (about ±5%), random
intercepts for verse, seed and run. Verdict rules as H1.

**Primary tokenizer (open point).** The registration gives both tokenizers but one verdict rule.
This file treats BPE as primary, as in H1, and reports bytes beside it; if the two disagree the
result is described as tokenizer-dependent. Confirm in the pre-registration before the tag.

**Reachability.** No registered simulation. From the analytic table in README.md, with 5 seeds the
90% confidence interval (CI) half-width is about 0.035 at a run-level standard deviation (SD) of
0.03 and 0.059 at 0.05, so *supported* is reachable if the run SD is below about 0.04 and the true
effect is small. Parser coverage matters for interpretation: on the training text 89.9% of nouns and
95.1% of verbs are fused, so the transform is a strong but incomplete fusionalization.

**How to describe the manipulation (every scenario).** "An information-preserving fusionalization
of Turkish: each suffix sequence becomes one portmanteau ending from a fixed table. It changes how
grammatical meanings are packaged, not which meanings are expressed. The invented endings are
regular and the table is fixed, so the result is more regular than natural fusional morphology,
which has allomorphy and stem changes."

---

## Supported

**Results paragraph.** Repackaging Turkish suffix chains as single portmanteau endings did not
change final learning: the fusionalized variant needed ⟨pct⟩ ⟨more / fewer⟩ bits than the identity
control with BPE (90% CI ⟨lo, hi⟩) and ⟨pct_B⟩ with bytes (⟨lo, hi⟩), both inside ±5%, so H2b is
supported. ⟨Learning speed (normalized area under the learning curve, AUC; exploratory for H2b):
⟨delta_auc⟩.⟩ Together with the case-marking transform on English (H4), which adds morphology to an
isolating-leaning language, ⟨summarize⟩. At this scale, then, how grammatical meanings are bundled
into affixes makes little difference to a small model when the meanings themselves are unchanged.

**Abstract sentence.** "Turning Turkish agglutinative suffix chains into fused endings changed
held-out bits by less than 5% (⟨pct⟩, 90% CI ⟨lo, hi⟩)."

**Headline claim.** "At fixed content, agglutinative versus fusional packaging of the same
meanings costs a small model less than 5%." Does not license: "fusional languages are as easy as
agglutinative ones" (one base language; artificial, perfectly regular fusion; natural fusional
morphology also brings allomorphy and irregularity that this transform does not add).

---

## Refuted

**Results paragraph.** Fusionalizing Turkish ⟨raised / lowered⟩ final bits: the fusionalized variant
needed ⟨pct⟩ ⟨more / fewer⟩ bits than the identity control with BPE (95% CI ⟨lo, hi⟩, outside the
±5% bounds), and ⟨pct_B⟩ with bytes (⟨lo, hi⟩), so H2b is refuted. ⟨If higher: replacing
predictable, separately reusable suffixes with one ending per combination gives the model more
distinct forms to learn from the same text; count of distinct word types rose from ⟨n0⟩ to ⟨n1⟩
(exploratory). If lower: shorter word forms with the same information shorten the sequences; report
tokens per verse (exploratory mediator).⟩ ⟨Agreement with H2: if the cross-language gap points the
same way, the two agree; if H2 is inconclusive, this is the only morphology result with a
verdict.⟩

**Abstract sentence.** "Turning Turkish agglutinative suffix chains into fused endings
⟨raised / lowered⟩ held-out bits by ⟨pct⟩ (95% CI ⟨lo, hi⟩), a causal effect of morphological type
at fixed content."

**Headline claim.** "Packaging the same meanings as fused rather than agglutinated endings makes
Turkish ⟨pct⟩ ⟨harder / easier⟩ for a small model." Name the mechanism only as an interpretation
unless the exploratory mediators support it.

**Tokenizer split.** If BPE and bytes give different verdicts: "The fusionalization cost depended
on the tokenizer: ⟨pct⟩ with BPE and ⟨pct_B⟩ with bytes. Part of the effect is therefore about how
the tokenizer segments the new endings, not about the model's learning of morphology." Headline:
tokenizer-dependent, no unqualified claim.

---

## Inconclusive

**Results paragraph.** The fusionalized variant needed ⟨pct⟩ ⟨more / fewer⟩ bits than the identity
control (BPE; 90% CI ⟨lo, hi⟩), so the data cannot tell a change under 5% from one over 5%; H2b is
inconclusive. The run-level SD was ⟨sd⟩⟨, above the 0.04 at which 5 seeds can show equivalence⟩.
With bytes the difference was ⟨pct_B⟩ (⟨lo, hi⟩).

**Abstract sentence.** Omit, or: "A causal test of morphological type on Turkish was inconclusive
(⟨pct⟩, 90% CI ⟨lo, hi⟩)."

**Headline claim.** None. Say in the discussion that the morphology question is open and that more
seeds would resolve it if the run SD is the cause.
