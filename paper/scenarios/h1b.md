# H1b: word order across scale at fixed content — pre-written results

**Registered test (prereg §5 H1b).** United Nations (UN) English at 5, 50 and 500 MB (megabytes of
English text); a core subject–object–verb (SOV) relinearization against a parse-and-relinearize
identity control; about 10M-parameter GPT-2 (Generative Pre-trained Transformer 2) models, byte-level
BPE (byte-pair encoding) trained per variant, 3 seeds (500 MB: seed 0 first, verdict provisional
until 3 seeds). At each size, TOST (two one-sided tests) on log₂ bits of SOV minus identity with
bounds ±0.070 (about ±5%, the smallest effect size of interest, SESOI), with document, seed and run
random intercepts; plus the slope of the SOV cost over log₂ size with its 95% confidence interval
(CI).

- **Supported:** TOST passes at all three sizes (90% CI inside ±0.070 at each).
- **Refuted:** at some size the 95% CI excludes 0 and the estimate lies outside ±0.070.
- **Inconclusive:** otherwise.
- **Positive control (manipulation check):** a local-shuffle "impossible language" (tokens shuffled
  in windows of 3, Kallini et al. 2024) against the same identity control. A supported H1b counts
  as evidence of no word-order cost only if the shuffle's cost at 500 MB has a 95% CI above
  +0.070; otherwise H1b is reported as **uninformative**.
- **Secondaries:** consistently head-final English (case marking on nouns and pronouns + SOV +
  postpositions + prenominal relative clauses), shown beside SOV in Figure 1; a ~40M-parameter
  capacity arm (SOV vs identity at 500 MB, or 50 MB if compute is short, 1–3 seeds);
  OpenSubtitles Turkish and Persian against English as a looser, non-counterfactual complement.

**Reachability.** No registered simulation covers H1b. From the analytic table in README.md, every
verdict is reachable at 5 and 50 MB if run-to-run standard deviation (SD) is below about 0.03 log₂
bits; at 500 MB with one seed the 90% CI half-width is about 1.9 × the run SD × √2, so supported is
reachable only if the run SD is below about 0.02. If it is larger, H1b is **inconclusive at 500 MB
until seeds 1–2 finish**, and that is the likeliest provisional verdict. The positive control is
very likely to pass: local shuffles destroy most word-order information and Kallini et al. find
large costs. Arzt et al. (2026) report SOV/SVO ratios of 1.00, 1.01, 1.06 and 1.10 at 5, 10, 100 MB
and 1 GB on natural languages; their pattern would give a cost inside the bounds at 5 MB and
outside them by 500 MB.

**How to describe the manipulation (every scenario).** "A core subject–object–verb permutation of
English: adverbials, obliques and prepositions keep their order, so the result is not a
typologically complete SOV language." Always give the parser's share of sentences changed and the
100-sentence hand check per size.

---

## Scenario 1 — Supported, positive control passes (no word-order cost at any size)

**Results paragraph.** Reordering English clauses to SOV did not change how well a fixed-size model
learned the same UN text at any data size we tested (Figure 1). Relative to the identity control,
the SOV variant needed ⟨pct_5⟩ (90% CI ⟨lo, hi⟩), ⟨pct_50⟩ (⟨lo, hi⟩) and ⟨pct_500⟩ (⟨lo, hi⟩)
more bits per held-out document at 5, 50 and 500 MB; all three intervals lie inside the registered
±5% bounds, so H1b is supported⟨; the 500 MB result rests on one seed with run-level variance
borrowed from the smaller tiers and is provisional until three seeds finish⟩. The cost did not grow
with data: the slope over log₂ size was ⟨slope⟩ per doubling (95% CI ⟨lo, hi⟩). The pipeline could
detect a word-order cost had there been one: the local-shuffle positive control cost ⟨pct_shuf⟩ at
500 MB (95% CI ⟨lo, hi⟩), well above the bounds. The consistently head-final variant, closer to a
natural SOV language, cost ⟨pct_hf⟩ at 500 MB (secondary). ⟨Capacity arm: with a ~40M-parameter
model at ⟨size⟩ the SOV cost was ⟨pct_40m⟩ (⟨lo, hi⟩; secondary, ⟨n⟩ seeds).⟩ By contrast, the SOV
penalty that Arzt et al. (2026) find across natural languages grows to about 6% at 100 MB and 10%
at 1 GB. At fixed content and model size, then, the SOV order itself does not reproduce that
growth.

**Abstract sentence.** "Holding content and model size fixed, reordering English to
subject–object–verb changed held-out bits by less than 5% at 5, 50 and 500 MB (largest: ⟨pct⟩,
90% CI ⟨lo, hi⟩), while a scrambled-order control cost ⟨pct_shuf⟩, so the growing SOV penalty
reported across natural languages is not reproduced by word order alone."

**Headline claim.** "At fixed content, an SOV clause order costs a 10M-parameter model less than 5%
from 5 MB to 500 MB, although the same pipeline detects a ⟨pct_shuf⟩ cost for scrambled order."

**Does not license.** "Word order never matters" (one base language, one model size, a core
permutation only); "Arzt et al. are wrong" (their gap may come from data amount, quality or
content, or from features that natural SOV languages bundle with verb-final order — say "the
growth they report is not explained by core clause order alone in our setting"); any claim above
500 MB or for larger models beyond the capacity arm.

---

## Scenario 2 — Supported, but the positive control fails (uninformative)

**Results paragraph.** The SOV variant stayed within ±5% of the identity control at all three sizes
(⟨pct_5⟩, ⟨pct_50⟩, ⟨pct_500⟩; 90% CIs inside the bounds), but the registered manipulation check
failed: the local-shuffle control's cost at 500 MB was ⟨pct_shuf⟩ (95% CI ⟨lo, hi⟩), not clearly
above +5%. Under the registered rule H1b is therefore uninformative: a model of this size on this
data may be unable to exploit word-order regularities of any kind, so the absence of an SOV cost
says nothing about SOV. ⟨Capacity arm: with ~40M parameters, the shuffle cost ⟨…⟩ and SOV cost
⟨…⟩ (secondary).⟩

**Abstract sentence.** "A scrambled-order control showed that ~10M-parameter models at up to 500 MB
are insensitive to word order, so our scale test cannot distinguish a word-order effect from none."

**Headline claim.** "At 10M parameters, models barely use word order at all, so small-model nulls on
word order are uninformative." This is itself a reportable, methodological result for anyone citing
small-model word-order nulls (it is exploratory as a general claim; registered only as a check).

---

## Scenario 3 — Refuted, cost grows with data (Arzt et al.'s pattern at fixed content)

**Results paragraph.** Reordering English to SOV made the same text harder to learn, and the cost
grew with data. At 5 MB the SOV variant needed ⟨pct_5⟩ more bits than the identity control (90% CI
⟨lo, hi⟩), at 50 MB ⟨pct_50⟩ and at 500 MB ⟨pct_500⟩ (95% CI ⟨lo, hi⟩, outside the ±5% bounds), so
H1b is refuted⟨; provisional on one seed at 500 MB⟩. The slope over log₂ size was ⟨slope⟩ per
doubling (95% CI ⟨lo, hi⟩, above 0). The consistently head-final variant cost ⟨pct_hf⟩ at 500 MB
(secondary): ⟨smaller than core SOV — consistent with harmonic head-final orders being easier, as in
H4 prediction 2 / similar — the cost is not specific to the inharmonic core permutation⟩. This
reproduces at fixed content the growth Arzt et al. (2026) report across natural languages (about 0%
at 5 MB, 6% at 100 MB, 10% at 1 GB), so at least part of their SOV penalty can be caused by word
order rather than by differences in data.

**Abstract sentence.** "Holding content and model size fixed, reordering English to
subject–object–verb raised held-out bits by ⟨pct_5⟩ at 5 MB and ⟨pct_500⟩ at 500 MB, reproducing
under controlled conditions the growing SOV penalty reported across natural languages."

**Headline claim.** "Word order alone causes an SOV cost that grows with data, from ⟨pct_5⟩ at 5 MB
to ⟨pct_500⟩ at 500 MB, with content fixed."

**Does not license.** "SOV languages are harder" (natural SOV languages have case, postpositions
and head-final morphology that the core permutation lacks; cite the head-final secondary); "the
whole of Arzt et al.'s gap is word order" (compare magnitudes only descriptively; their models,
data and metric differ). If the head-final variant shows no cost, the headline must say "an
inharmonic SOV order", not "SOV".

---

## Scenario 4 — Refuted, constant cost (no growth)

**Results paragraph.** The SOV variant cost more than 5% at ⟨every size / size⟩ (⟨pct_5⟩,
⟨pct_50⟩, ⟨pct_500⟩; 95% CI at ⟨size⟩ ⟨lo, hi⟩), so H1b is refuted, but the cost did not grow
with data: the slope over log₂ size was ⟨slope⟩ (95% CI ⟨lo, hi⟩, including 0). A constant penalty
of this kind is what one expects if the reordered text is simply less predictable at every scale,
for example because it lengthens dependencies (prepositions and head-initial modifiers stay in place
around a verb-final clause), rather than a cost that only larger data reveals. ⟨Head-final secondary
result.⟩ It does not match the pattern of Arzt et al. (2026), where the gap is absent at 5 MB and
appears only at 100 MB and above.

**Abstract sentence.** "With content fixed, an SOV clause order cost about ⟨pct⟩ at every data size
from 5 to 500 MB, a constant penalty rather than the growing one reported across natural languages."

**Headline claim.** "Word order has a small, constant cost at fixed content; it does not grow with
data." The cause ("dependency length") is an interpretation; label it as such unless H4 prediction 1
supports it.

---

## Scenario 5 — Refuted, cost shrinks with data (or SOV is easier)

**Results paragraph.** The SOV variant differed from the identity control by more than 5% at
⟨size⟩ (⟨pct⟩, 95% CI ⟨lo, hi⟩), so H1b is refuted, but the difference ⟨shrank with data (slope
⟨slope⟩, 95% CI ⟨lo, hi⟩, below 0) / favoured SOV⟩. ⟨If shrinking: a reordering that is costly at
5 MB is absorbed once the model sees enough text, the opposite of the growth reported by Arzt et al.
(2026). If SOV is easier: describe the direction plainly and check the parser's share-changed and
hand-check numbers for an artefact, e.g. reordering that removes rare constructions.⟩

**Abstract sentence.** "With content fixed, the cost of an SOV clause order ⟨fell from ⟨pct_5⟩ at
5 MB to ⟨pct_500⟩ at 500 MB⟩, the opposite of the trend reported across natural languages."

**Headline claim.** "At fixed content, a word-order cost shrinks rather than grows with data." Only
after ruling out a parser artefact at the size where it appears.

---

## Scenario 6 — Inconclusive

Two likely forms. Use the one that applies.

**6a. Inconclusive because 500 MB has one seed (provisional).**

**Results paragraph.** At 5 and 50 MB the SOV variant stayed within ±5% of the identity control
(⟨pct_5⟩, 90% CI ⟨lo, hi⟩; ⟨pct_50⟩, ⟨lo, hi⟩). At 500 MB the estimate was ⟨pct_500⟩, but with one
seed so far the 90% CI ⟨lo, hi⟩ crosses the bounds, so H1b is inconclusive for now; the run-level SD
from the smaller tiers was ⟨sd⟩. The slope over log₂ size was ⟨slope⟩ (95% CI ⟨lo, hi⟩). The
positive control cost ⟨pct_shuf⟩ at 500 MB. The verdict will be updated when seeds 1–2 finish and
the later verdict will stand.

**Abstract sentence.** "Reordering English to SOV changed held-out bits by less than 5% at 5 and
50 MB; at 500 MB the estimate (⟨pct⟩) is not yet precise enough for a verdict."

**Headline claim.** "No SOV cost up to 50 MB at fixed content; the 500 MB result is pending." The
5 and 50 MB results already cover Arzt et al.'s 5 → 100 MB transition, so the comparison can be
stated for that range.

**6b. Inconclusive because the effect sits near the bounds.**

**Results paragraph.** The SOV cost was ⟨pct_5⟩, ⟨pct_50⟩ and ⟨pct_500⟩ at 5, 50 and 500 MB. At
⟨size⟩ the 90% CI ⟨lo, hi⟩ crossed the ±5% bound, and ⟨the point estimate lay inside the bounds /
the point estimate lay outside the bounds but the 95% CI included 0⟩, so the registered rule gives
inconclusive: the data cannot tell a cost under 5% from one over 5%. The slope over log₂ size was ⟨slope⟩ (95% CI ⟨lo, hi⟩) ⟨, which does / does not
exclude growth⟩.

**Abstract sentence.** "With content fixed, an SOV order cost between ⟨lo⟩ and ⟨hi⟩ percent at
500 MB, too close to our 5% margin for a verdict."

**Headline claim.** Report the slope, not the verdict: "At fixed content the SOV cost ⟨does not
detectably grow / grows by ⟨slope⟩ per doubling⟩ from 5 to 500 MB."

---

## Secondaries (any H1b verdict)

- **Capacity arm (secondary).** "With a ~40M-parameter model at ⟨size⟩, the SOV cost was ⟨pct⟩
  (⟨lo, hi⟩, ⟨n⟩ seeds), ⟨similar to / larger than⟩ the 10M result, so ⟨model capacity does not /
  may⟩ limit what the fixed-size result shows." If it differs from the 10M result, the H1b headline
  must name the model size.
- **OpenSubtitles Turkish and Persian against English (secondary, not counterfactual).** "On
  subtitles aligned through English, Turkish and Persian needed ⟨…⟩ more bits than English at 5 MB
  and ⟨…⟩ at 15 MB. These languages differ from English in far more than word order, and the
  5–15 MB range is only 3×, so this is a loose complement, not a test."
