# Internal review, round 2: "Same Content, Different Grammar"

Mock NeurIPS review, written Dec 21, 2026, of `main` at fb8a13b: the 45-page draft in
`paper/sections/` (after PR 62 and PR 70), `prereg/PREREGISTRATION.md` and `prereg/DEVIATIONS.md`
(after PR 75), `configs/`, `src/scdg/train.py`, `src/scdg/analysis/`, the parser check in
`results/counterfactual/ud_parser_check.md` and `typology/data/features_coded.csv`. No registered
result exists yet, so this reviews the design, the registration and the story the paper is set up to
tell. It focuses on what changed since `paper/REVIEW.md` (PR 42) and on problems that review missed.

Three reviewers: **R1** a typologist, **R2** an ML-scaling researcher, **R3** a statistician.
Severity: **Critical** = could sink the paper as designed. **Major** = will be raised and needs an
answer. **Minor** = fix before posting. Section 6 routes each fix and says whether it must land
before the `prereg-v1` tag.

## 0. Verdict in one paragraph

The design is much better than in round 1. Every critical item from REVIEW.md was adopted in the
registration: a compression baseline, a stated H2 power problem plus a Turkish counterfactual (H2b),
an H1 power table, and a positive control and capacity arm for H1b. The weak point has moved. The
paper now rests on H1b, and H1b as specified tests an English variant with the order
subject–object–verb–oblique (the S-O-V-X order of Mande, not the verb-final order of the Turkish,
Hindi or Japanese type that drives the Arzt et al. gap). It checks sensitivity with a positive control
far stronger than the 5% effect it must detect. It trains the 500 MB models with a recipe tuned on
1 MB of Bible text with about 1,000 tokens per step. And the registration contradicts itself on
whether SOV should cost anything. Separately, the abstract, introduction and Appendix D say no
held-out text was scored before the registration. The deviations log says otherwise. That is the
first thing a hostile reviewer will find, and it is a text fix.

| Reviewer | Soundness (1–4) | Presentation (1–4) | Significance (1–4) | Originality (1–4) | Overall (1–6) | Confidence (1–5) |
| --- | --- | --- | --- | --- | --- | --- |
| R1 typologist | 2 | 3 | 3 | 3 | 3 (borderline reject) | 4 |
| R2 ML scaling | 2 | 3 | 2 | 3 | 3 (borderline reject) | 4 |
| R3 statistician | 3 | 3 | 3 | 3 | 4 (borderline accept) | 4 |

**Meta-review:** borderline, about 5/10 on the old scale (round 1: 4–5). With the Critical items
below fixed before the tag, and clean H1b results, a realistic ceiling is 4–5 out of 6 (weak accept to
accept). Without them, a null H1b will be read as "a weak manipulation on an under-trained model found
nothing", which is the outcome the story cannot survive.

## 1. What changed since REVIEW.md, and what still holds

| Round-1 item | Status on `main` | Remaining gap |
| --- | --- | --- |
| C1 no compression baseline | Registered: character KN 5-gram for the refit, byte 5-gram reported (Appendix F). The scorer refuses test books before the tag. | Only in the appendix. The main text (§6) never mentions it, though it is the paper's answer to "bits = length". See T3. |
| C2 H2 unidentified | Prereg states H2 is expected to be inconclusive. H2b Turkish fusionalize added. Grambank flexivity added as a continuous secondary. | H2b manipulates cumulative exponence only, not flexivity (see R1-2). Main text §3 does not list H2b. |
| C3 H1 power | Power table in prereg §5 (P(supported \| 0) = 0.06–0.09 at residual SD 0.10). Low-powered rule added. | The rule is right. The paper still lists H1 and H2 as contributions (see T1). |
| C4 H1b positive control, capacity | Local shuffle (window 3) registered as a gate on interpreting H1b. 40M arm registered as compute-permitting. | Positive control too strong to calibrate a 5% test (R3-2). 40M arm is unscheduled before Dec 24 (R2-3). |
| M1 content-identical / edition age | "Content-parallel" used. Pre-1950 refit registered. | Limitations still carries the authornote asking to register it (T5). |
| M2 final vs dev-best checkpoint | Dev-best secondary registered; dev bits logged every checkpoint. | Not in the main text. Matters more for UN 5 MB than for the Bible (R2-4). |
| M3 gate cannot fail | Residualized G1a/G2 registered. | §4.4 still a full subsection for a contingency that will not run (T6). |
| M4 bootstrap | Prereg: two-stage cluster bootstrap. | Paper §6 still says "stratified by family" (T3). 17 clusters is too few for a percentile cluster bootstrap (R3-4). |
| M5 H4 existence claim | Speed SESOI (2%) and three signed predictions registered. | Missing from the paper's §3 and §6 (T2, T3). Prediction 1 contradicts H1b's framing (R1-1). |
| M6 two bases, parser accuracy | Parser check done: coverage and agreement per variant. Turkish base added. | The numbers are bad for several confirmatory transforms and no rule acts on them (R1-3). |
| M7 prereg integrity | Many pre-tag changes logged with "seen" column; pilot leak disclosed. | Still not tagged or archived; trainer has no test-split guard; abstract claims no test scoring (C0). |
| M8 related work | Koplenig, Gerz, Hahn, Futrell, Bentz now cited. | Done. |

## 2. Critical issues

### C0. The paper says no held-out text was scored before the registration. The log says one pilot did. (R3)

The abstract ("All hypotheses, tests and equivalence margins were pre-registered before any held-out
text was scored"), the introduction (last paragraph) and Appendix D ("frozen ... before any held-out
book was scored") all make this claim. The last row of the deviations table discloses a pilot at 23:48
UTC on Dec 20 that scored the test books and from which a Mandarin value was read. A reviewer who reads
the appendix will see the main text contradicted by its own log and stop trusting the "Seen" column.

The disclosure itself is fine and cheap; the contradiction is not. Two further problems make it worse.
First, `src/scdg/train.py` still defaults to `--eval-split test` and has no tag guard, unlike the n-gram
scorer. `train-matrix.yml` only blocks `extra_args` on non-pilot arms; it does not force pilots onto the
dev split or refuse reported arms before the tag. The leak can recur. Second, the registration has been
amended about 25 times in 48 hours by the people who will analyse it, and it is still not timestamped
by a third party. "Pre-registered" will be challenged unless the tag and archive happen before any
further run is launched.

*Fix.*
1. Text (all three places): "registered before any reported run was trained; one pipeline pilot
   scored the test books once before the guard existed (Appendix D)". (Paper thread.)
2. Code: `train.py` refuses `--eval-split test` unless `prereg-v1` exists in the checkout (same check as
   `scripts/ngram_baseline.py`), and `train-matrix.yml` forces `--eval-split dev` on `*-pilot` arms.
   (Prereg thread, with whoever owns the trainer.)
3. Tag `prereg-v1` and archive it in Software Heritage before any reported run starts, not at posting
   time. Put the SWHID in Appendix D.

### C1. H1b's confirmatory SOV variant is the wrong kind of SOV, and the registration predicts both "no cost" and "cost" for it (R1)

The core S/O/V transform reorders subject, object and verb and "leaves the order of adverbials,
obliques and adpositions unchanged". In English, obliques and adverbials follow the verb, so the output
is S-O-V-X ("the committee the report adopted at its meeting in Geneva"). WALS 81A codes this as SOV,
but it is a rare subtype (Mande, Dryer's OVX). The SOV languages behind the Arzt et al. gap (Hindi,
Turkish, Japanese, Korean, Persian, Tamil) are verb-final with X-O-V or O-X-V order. They also have
postpositions, prenominal modifiers and case. The transform therefore tests "object before verb with
everything else English", which is neither the natural type nor the harmonic one.

The registration then says two incompatible things about this variant:
- H1b states that SOV changes final surprisal by less than 5% at every size.
- H4 signed prediction 1 states that the same core SOV transform of English, "an inharmonic order with
  longer dependencies", learns slower than identity, citing dependency-length minimization.

A typologist will say the second is the better-motivated prediction. A model-free argument then gives
H1b a reason to come out "refuted" that has nothing to do with the SVO advantage in natural languages:
inharmonic order costs more, whichever language does it. If H1b comes out "supported", the paper must
explain why its own signed prediction failed.

*Fix (before the tag; pick one):*
1. **Preferred.** Make H1b test a verb-final variant: S, O, obliques and adverbials all precede the
   verb (X-O-V), with prepositions kept. Keep the current S-O-V-X variant as a secondary. Keep the
   consistent head-final variant as the registered secondary that is closest to a natural SOV language.
   State a theory-based expectation for each: harmonic head-final ≈ identity; inharmonic orders cost.
2. **Minimum.** Keep the variant, rename it accurately everywhere ("object–verb order, obliques
   post-verbal"), and make the consistent head-final variant co-primary for H1b with a Bonferroni
   split (α/2 each). Reconcile H1b's framing with H4 prediction 1 in one sentence of the prereg.

Either way, the head-final variant adds case marking, so it changes two features at once. If compute
allows, add a head-final variant without case at 5 and 50 MB so harmony and case can be separated.

### C2. The positive control cannot show that H1b detects a 5% effect, and it says nothing about growth (R3, R2)

The registered positive control is a fixed local shuffle within windows of 3. H1b is interpretable
only if this control costs more than +0.070 at 500 MB. Two problems:

1. **Level, not sensitivity.** A window-3 shuffle is likely to cost far more than 5% (Kallini et al.
   report clear perplexity gaps at much larger scale). Passing it shows the pipeline can see a large
   effect, not a 5% one. A reviewer will say "your test detects 30% effects and you claim the absence
   of 5% ones."
2. **Growth.** The Arzt claim is that the SOV gap *grows* with data. A deterministic shuffle is a
   fixed bijection that a model can learn, so its cost probably *shrinks* with data. The control then
   validates nothing about the slope, which is the quantity the headline is about.

*Fix (before the tag; cheap at 5 and 50 MB):*
1. **Graded control.** Apply the shuffle to a fixed fraction *p* of sentences (for example
   *p* = 0.1, 0.25, 1.0, chosen by a hash of the sentence ID so the choice is deterministic). Register
   the dose–response at 5 and 50 MB, and *p* = 0.25 at 500 MB if compute allows. The test "detects 5%"
   if the CI at the dose that costs about 5% excludes 0.
2. Report the positive control's slope over log size beside the SOV slope, and say in advance that a
   shrinking control cost does not validate the slope test. If no growth-validating control is
   possible within budget, say that H1b can establish the absence of a *level* effect at each size but
   only describe the slope.

### C3. Transform-specific parser errors are large, sit inside the effect, and no rule uses the numbers (R1, R3)

`results/counterfactual/ud_parser_check.md` gives agreement on changed sentences (output from the
predicted parse equals output from the gold parse). For confirmatory transforms:

| Variant | Coverage | Agreement on changed sentences |
| --- | --- | --- |
| eng SOV (H1b primary, H4) | 59% | 72.7% |
| eng SOV + case_pron (2×2) | 69% | 69.5% |
| eng head_final | 51% | 75.1% |
| hin SVO | 75% | 62.3% |
| hin VSO | 97% | 66.9% |
| hin head_initial | 97% | 76.3% |

So for English SOV, about 41% of sentences are untouched and about 16% of all sentences (0.59 ×
0.27) come out in an order that the rule would not have produced from a correct parse. The identity
control absorbs parser noise common to all variants, not these transform-specific errors. Two biases
follow, in opposite directions. The untouched share dilutes a true effect (a 10% cost on fully SOV text
shows up as about 6%). The inconsistent share adds irregularity, which costs bits on its own (the paper
cites Mayer Martins et al. for exactly this). UN text has longer, more formal sentences than the EWT
development set, so agreement there is probably lower. The only registered check at scale is a
100-sentence hand check per size.

*Fix:*
1. Register a **per-sentence decomposition** as a secondary for H1b and H4: the effect on test
   sentences the transform changed versus those it left unchanged. Unchanged sentences should show
   about 0. A non-zero effect there indicates a tokenizer or context artefact. The changed-sentence
   effect is the dose-adjusted estimate. This is free: it uses existing per-sentence bits.
2. Register a **parse-noise control** at 5 and 50 MB: identity text in which the same share of
   sentences as the SOV variant's error rate gets a random swap of two constituents. Its cost bounds how
   much of an SOV effect could be parser noise.
3. Register a minimum agreement on changed sentences (for example 70% on the UD dev set) for a
   transform to stay confirmatory. On current numbers this moves Hindi SVO and VSO to exploratory. Do
   it before the tag, as the prereg already does for transforms that fail unit tests.
4. In the paper, put coverage and agreement in the main text next to each effect, not only in
   Appendix C.

### C4. The 500 MB models are trained with a recipe that was tuned for 1 MB, and the headline may not exist by posting time (R2)

`configs/scale.yaml` inherits everything from `bible.yaml`: learning rate 1e-3, batch 32 items, 10
epochs. For UN English that is one sentence per item, so about 1,000 tokens per step. At 500 MB this is
on the order of 10^6 optimizer steps and about 1.1–1.2 billion tokens (10 epochs × roughly 120M tokens;
check against the measured BPE ratio). By the memory's Mac figure (6.9 h per 200M tokens), one such run
takes about 40 hours, not the 15 hours in the compute notes; hosted 4-CPU runners are slower. A
2.8M-parameter Bible sweep says nothing about the learning rate or batch size a 10M model needs on
500 MB, and 1,000 tokens per step is two to three orders of magnitude below normal for this regime. A
scaling reviewer will say that a null at 500 MB reflects an under-optimized model. Capacity is a real
but secondary issue: 10M parameters on about 120M tokens per epoch is close to compute-optimal, so the
40M arm matters less than the round-1 review suggested, and the optimizer recipe matters more.

*Fix:*
1. Before the tag, run a **variant-blind** check on the identity variant at 50 MB, scored on UN dev
   documents only: 3 learning rates × 2 batch sizes (for example 32 and 256 sentences), 1 epoch. Freeze
   the winner for every H1b variant and the UN six. Selection on identity dev data cannot favour any
   variant. Log it as a deviation.
2. Fix the **token budget** per size rather than inheriting 10 epochs: for example 10 epochs at 5 and
   50 MB and 2 epochs at 500 MB. This is about 5× cheaper at 500 MB and loses little. Register it.
3. Score the identity models on FLORES English in bits per English character and print them beside
   Goldfish English at 5, 10 and 100 MB. That shows readers which regime the models are in.
4. Plan the arXiv story for the case where 500 MB has one seed or is missing on Dec 24. The registered
   text already labels it provisional; the abstract and Figure 1 caption should too.

## 3. Major issues

### R1 (typologist)

**R1-1. "Agglutinative vs fusional" is a holistic type that typologists no longer use.** H2 codes one
morphological type from WALS 20A, 21A, 22A and 26A. Those chapters measure different things (fusion of
formatives, exponence, synthesis, affix position), and Haspelmath (2009) and Bickel & Nichols argue that
they do not covary enough to define types. Since H2 is registered as expected inconclusive anyway, the
paper should lead with the dimensions (flexivity, exponence, synthesis) and present the binary label as
the registered test it is. Cite the critique in §2.

**R1-2. H2b "fusionalizes" Turkish by cumulative exponence only.** Each suffix bundle becomes one CVC
ending with vowel harmony, through a fixed bijective table (111 noun and 329 verb bundles). Real fusional
systems are hard because of flexivity: inflection classes, stem alternation, lexically conditioned
allomorphy. That is what Grambank flexivity measures and what H2's own secondary uses. A regular
one-to-one portmanteau is mostly a change of segmentation and length. Under BPE the tokenizer may learn
the 440 endings as tokens and erase the difference, so H2b is likely to come out "supported" by
construction. *Fix:* add a second Turkish variant with flexivity: assign each noun and verb lemma
deterministically (hash of the lemma) to one of k = 3 inflection classes with different ending tables.
This is still information-preserving given the lemma. Report byte-length change for both variants.
Name one tokenizer as primary for H2b (the prereg says "under both tokenizers" with "verdict rules as
H1", which gives two verdicts).

**R1-3. Hindi word-order transforms.** Agreement of 62–67% on changed sentences (SVO, VSO) means a
third of the changed Hindi sentences are wrong. Hindi relative-clause postposing changes 2% of
sentences. See C3, fix 3.

**R1-4. The Uyghur script contrast isolates encoding, not script type.** Arabic-script Uyghur (UEY)
writes every vowel and is coded "alphabet" in `features_coded.csv`. The contrast is two alphabets with
different glyphs and UTF-8 widths (2 bytes against 1). It is clean and worth having, but the paper says
it "isolates the writing system". Say "isolates the encoding (glyph set and bytes per character) with
script type held fixed". The Arabic romanization pair is the one that changes script type
(abjad → alphabet), and the vocalized source makes it closer to an encoding change too.

**R1-5. German and Dutch drop out of H1.** WALS codes them "no dominant order". With 18 SOV versus 23 SVO
languages in the confirmatory sample, the SOV side is 5 Indo-Iranian (hin, urd, ben, ory, pes), 3
Dravidian, 3 Turkic and 7 others (jpn, kor, mya, amh, som, quy, ipk). Say in §3 which languages carry the adjusted
contrast, so the reader can see how narrow it is.

### R2 (ML scaling)

**R2-1. Fixed model size makes "scale" mean "data", while the comparison is to a study whose model
grows.** Goldfish uses 39M at 5–10 MB and 125M at 100 MB–1 GB, and the gap appears at that step. The
40M arm is the only bridge and is "compute-permitting" with no slot before Dec 24 in the run plan.
*Fix:* if it cannot run at 500 MB, run 40M SOV versus identity at 50 MB with 1 seed on the Mac Mini
(cheaper with the C4 token budget). Say in the paper which comparison it supports.

**R2-2. Per-sentence scoring with no context.** UN items are single sentences (block 512, sliding window
for longer ones) and Bible verses are scored alone. Word-order effects that depend on discourse
(topicalization, given-before-new) cannot show up. That is a defensible choice, but say so, since it
biases toward a null.

**R2-3. Equal epochs give token-hungry variants more compute.** True for H1b and H4 too: case_pron
and gender add tokens, so those variants get more steps of gradient signal per unit of content. The
compute view is exploratory. Report tokens per sentence per variant beside every effect.

**R2-4. 10 epochs on 5 MB with a 10M model will overfit; 10 epochs on 500 MB will not.** The final
checkpoint then measures different things at different sizes, which feeds straight into the slope.
The dev-best secondary handles this. Make it visible in Figure 1 (both endpoints) rather than burying
it.

**R2-5. Learning-speed metric.** Normalized AUC excludes the untrained checkpoint (good), but the first
checkpoint at 5% of training is still dominated by unigram learning, whose cost scales with tokens per
verse. A variant that adds tokens therefore gets a higher early curve and a larger normalized AUC for a
reason unrelated to grammar. *Fix:* register a sensitivity version of the H4 speed test that starts the
integral at the 20% checkpoint.

### R3 (statistician)

**R3-1. H1 and H2 will almost certainly be inconclusive, and the paper still lists them as
contributions.** The power table gives P(supported | effect 0) of 0.06–0.09 at a residual SD of 0.10.
The spread of Mielke et al.'s per-language difficulties suggests the realized SD will be at least that.
Contribution 3 should say "registered tests that our sample can only bound", and the introduction should
not promise verdicts.

**R3-2. Positive control calibration.** See C2.

**R3-3. H3's test statistic is the difference to a maximum.** D = ΔR²(writing) − max(three grammatical
ΔR²), with a percentile bootstrap CI. The bootstrap is not consistent for a maximum of near-tied
quantities, and the maximum is biased upward. *Fix:* register the same decision as an intersection–union
test: writing beats each grammatical block in a one-sided 95% interval. That is the same claim with
regular statistics. Also, adjusted marginal R² from ML-fitted LMMs is non-standard. Give the formula
and cite Nakagawa & Schielzeth (2013).

**R3-4. Few clusters.** The two-stage cluster bootstrap resamples 17 families, 10 of them singletons.
Percentile cluster bootstraps under-cover with fewer than about 30 clusters (Cameron, Gelbach and
Miller 2008). *Fix:* use a wild cluster bootstrap (Rademacher weights at family level) or report the
language-level bootstrap as primary and the family version as a sensitivity check.

**R3-5. Singular fits.** With 10 singleton families, language and family intercepts are not separately
identified for most languages, and lme4 will often return a singular fit with a family variance of
zero. The prereg has no rule for that case. *Fix:* register it: if singular, refit without the family
term and report both. Do not choose after seeing which one passes.

**R3-6. H1b refutation is a union over three sizes.** "Refuted if at any size" gives three chances to
refute, about 14% false refutation at α = 0.05 for independent sizes. *Fix:* Holm across the three
sizes for the refutation branch. Support (all three pass TOST) is an intersection and needs no
correction.

**R3-7. H1b with 3 seeds has about 2–4 degrees of freedom.** The run-level variance comes from six runs
per size. With one seed at 500 MB, the prereg borrows run variance from 5 and 50 MB. Run-to-run
variance usually falls with data, so this is conservative, which is acceptable, but state it. The slope
over three sizes is descriptive and should be called that.

**R3-8. G3 from eight languages.** The variance share is estimated from eight between-translation
contrasts. Report its CI. A point estimate of 0.15 with an interval to 0.45 does not mean translation
noise is small.

## 4. Text and consistency fixes (paper thread)

- **T1. Abstract, introduction, Appendix D:** the pilot disclosure (C0). Contribution 3 rewording
  (R3-1). Abstract and Figure 1 caption say the 500 MB tier is provisional until 3 seeds.
- **T2. §3 hypotheses:** add H2b. Add to H1b the positive-control condition and the capacity
  secondary. Add to H4 the 2% speed SESOI and the three signed predictions. Describe the SOV variant
  accurately (C1).
- **T3. §6 analysis:** "stratified by family" becomes the registered two-stage cluster bootstrap
  (and whatever R3-4 decides). Add the character 5-gram baseline and the neural-minus-baseline refit as
  registered secondaries (one paragraph, pointing to Appendix F). Add the dev-best checkpoint secondary,
  the pre-1950 refit, the Bible-derived byte-premium refit and the H1/H2 low-power rule. The
  counterfactual list says "English and Hindi", but H2b and Figure 5 use a Turkish base.
- **T4. §5 models:** "context of 1,024 tokens, long enough for the longest verse under byte-level
  input" is wrong. Byte runs use 6,144 positions (longest unit 5,146) and have about 3.0M parameters.
  The prereg still says "one value between 1M and 3M"; the paper says 2–3M.
- **T5. Limitations:** remove the authornote asking to register the pre-1950 refit (it is registered)
  and cite the refit. Put the parser agreement numbers here (C3). Reconcile "an exploratory 3M and 30M
  check covers six languages" with the robustness list in §7.
- **T6. §4.4 synthetic arm:** cut to two sentences in §6.6 and move the rest to Appendix D. The G1a and
  G2 gates will pass, and reviewers will read a full subsection as padding.
- **T7. Introduction:** "50 languages from 18 families" first, then "49 in 17" later. Lead with the
  confirmatory sample.
- **T8. Uyghur pair** described as an encoding contrast (R1-4).
- **T9. Table 3 (hypotheses):** add rows for the positive control at 500 MB and the realized residual
  SD for H1 and H2, since both condition how the verdicts are read.
- **T10. Related work:** cite the critique of holistic morphological types (Haspelmath 2009, "The
  agglutination hypothesis: a belated empirical investigation") and Dryer on OV with post-verbal
  obliques (the S-O-V-X type). Verify both before citing.

Pre-registration text inconsistencies (prereg thread): §3 still gives 6,823 units and 673 test units,
while DEVIATIONS and the paper give 6,853 and 685. The optimizer row says the pilot held out "dev book
Mark", which is not one of the registered dev books. Design-change row 9 says "50 languages in 18
families".

## 5. What the story should be

The round-1 recommendation (causal effects at fixed content across scale, with the 50-language arm as
backdrop) still holds. Two refinements:

1. **Make it about harmony, not about SOV.** With C1 fixed, H1b and H4 together can say something
   sharper than "SOV is fine": a harmonic verb-final English costs about nothing at any scale, while
   inharmonic orders cost something. That links the SVO-advantage debate to dependency-length
   minimization (Futrell et al. 2015; Hahn et al. 2020), which the paper already cites. If the result
   goes the other way, that is a finding too, and the positive-control dose–response (C2) shows it is
   not a sensitivity failure.
2. **Treat the 50-language arm as a measurement of how much is length.** The headline number there is
   the neural-versus-5-gram comparison: does a 2–3M-parameter model rank languages any differently from
   a character 5-gram? If not, say so in one sentence. That is a useful negative for the Mielke et al.
   line of work, and it pre-empts the reviewer who says "bits = bytes".

## 6. Fix routing

| Fix | Owner thread | Before the tag? |
| --- | --- | --- |
| C0 trainer test-split guard, pilot arms forced to dev, tag and Software Heritage archive before any reported run | Write the pre-registration (with the trainer owner) | Yes |
| C1 verb-final H1b variant or co-primary head-final; reconcile with H4 prediction 1 | Write the pre-registration; counterfactual transforms build the variant | Yes |
| C2 graded positive control (dose *p*); positive-control slope rule | Write the pre-registration; counterfactual transforms | Yes |
| C3 per-sentence decomposition, parse-noise control, agreement threshold for confirmatory transforms (moves Hindi SVO/VSO) | Write the pre-registration | Yes |
| C4 variant-blind LR and batch check at 50 MB; per-size token budget; FLORES BPEC vs Goldfish | Write the pre-registration; run schedule | Yes (before UN runs) |
| R1-2 Turkish flexivity variant; primary tokenizer for H2b | Write the pre-registration; counterfactual transforms | Yes |
| R2-1 40M arm at 50 MB if 500 MB cannot run | Run schedule | Schedule only |
| R2-5 H4 speed from the 20% checkpoint (sensitivity) | Write the pre-registration | Yes |
| R3-3 to R3-6 intersection–union H3, wild cluster bootstrap, singular-fit rule, Holm across sizes for H1b refutation | Write the pre-registration; analysis code | Yes |
| T1–T10, prereg text inconsistencies | Draft the NeurIPS paper; prereg text to Write the pre-registration | Text: no. Prereg text: yes |
