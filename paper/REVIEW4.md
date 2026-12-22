# Internal review, round 4: "Same Content, Different Grammar"

This is a mock NeurIPS review written on Dec 22, 2026, at about 04:00 UTC. It reviews the NeurIPS-layout build of `main` at `54fb77d` together with the generated results from the open PR 163, which wires in the 02:03 UTC interim of 428 runs. It also covers:

- the latest interim on the `progress` branch (`interim/INTERIM.md`, 03:17 UTC, the same 428 runs);
- the paper text for four new exploratory analyses that has been sent to the authors but is not yet in `paper/sections/`. These are content share (PR 167), ranking stability (PR 166), Llama robustness (PR 168) and the translation fingerprint (PR 169), plus the Dec 22 results stress test.

The build compiles, the log check is clean, and the main text ends on page 7 of 9.

The panel has three reviewers who wrote independently: **R1**, a linguist (typology and syntax); **R2**, an ML scaling and tokenization researcher; and **R3**, a statistician who works on pre-registered studies. Each reviewer was asked to focus on what changed since `REVIEW3.md` (PR 133, `f1320a5`). Thirteen paper PRs have merged since then, including the NeurIPS cut, the results wiring, the claims audit, the co-author addition, the anonymous build and the proofread.

Severity levels: **Critical** means a reviewer would argue for rejection on it. **Major** means it will be raised and needs an answer in the paper. **Minor** means fix it before posting. Section 5 ranks the fixes that need **no new training runs**.

> **Interim numbers.** Every result number below comes from an interim look at an incomplete study and is exploratory. It does not change the registered plan.

## 0. Verdict

The paper is better written and more honest than in round 3:

- The inferential target is stated.
- The 5-gram comparison and the CJK diagnosis are in the main text.
- The Limitations section now concedes the main weaknesses: the speed grid, the data/repetition coupling, and that no edit turns English into an SOV language.
- Provisional marking is systematic.

It is still not a paper with a result. H1b, the headline, has **0 of 76** runs in, and both 500 MB seed-0 runs failed. Figure 1 is simulated. Every hypothesis paragraph is `[PENDING]`. Meanwhile the pipeline already produces interim estimates that the paper does not show: H1 +0.092 log2 bits (low-powered), the Bible counterfactual costs, and the 5-gram refit.

The panel found three new problems that round 3 did not see:

1. **The H1b variant center-embeds clausal complements.** The verb-final rule moves `ccomp`/`advcl` before the verb and keeps their initial complementizer. No natural OV language does this for finite complement clauses. The paper's "Persian is one example" defence fails for any sentence with a clausal dependent, and UN prose is full of them. (R1 C1; verified in `src/scdg/counterfactual/reorder.py:167-202`, whose own docstring lists "clausal complements" among the moved material.)
2. **The Dec 22 post-tag deviation is not in the paper.** The paper says "Three changes followed the freeze commit … Results seen: none, in all three" (`D_gate_and_prereg.tex:117-123`). However, `prereg/DEVIATIONS.md:7` (Dec 22) aligns several rules after the tag: the H4 Holm completeness rule, H1b needing all three sizes, G2 completeness, the failed-run rule and the singular-fit refit condition. That row records that interim G1a values and an H1 estimate had been seen. (R3 C1)
3. **The verdict wording will overstate results once the paragraphs fill in.** The registered "refuted" rule only requires the 95% CI to exclude zero and the point estimate to lie outside ±0.070. The scenario text glosses this as "outside the ±5% bounds", which reads as "the effect is at least 5%". In the interim, the unadjusted H1 secondary is "refuted" with 95% CI [0.028, 0.185], so the interval reaches down to 2%. (R3 M2)

| Reviewer | Soundness | Presentation | Significance | Originality | Overall (1–6) | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| R1 linguist | 2 | 3 | 3 | 3 | 3 (borderline reject) | 4 |
| R2 ML scaling | 2 | 2 | 2 | 3 | 3 (borderline reject) | 4 |
| R3 statistician | 3 | 3 | 2 | 3 | 4 (borderline accept) | 4 |

**Meta-review: borderline reject, mean 3.3.** Round 3 scored 4, 3 and 4. The drop comes from two sources. R1 now sees a validity problem in the headline transform. R2 and R3 penalise a draft whose headline promises a causal estimate it doesn't have, while the evidence that does exist is held back.

All three reviewers say the same thing: report what exists, rescope to what v1 can show, and describe the transforms exactly. With fixes 1–8 from section 5 and H1b at 5 and 50 MB, the panel expects about 4, 4 and 5.

## 1. What changed since REVIEW3, point by point

| REVIEW3 point | Status | Evidence |
| --- | --- | --- |
| 5-gram in main figure/table; explain CJK (R2 S1) | **Partly fixed** | ρ and the CJK deficit are in the abstract and §4.3, and App. J decomposes them. Table 1 has only a ρ row, with no neural−5-gram column. "Not the network" overclaims (R2 M3). |
| BPE overfits, byte still improving (R2 S2) | **Partly fixed** | Stated in §6 and App. D, and a dev-best column was added (still `??`). B.6 still reads byte−BPE gaps as script effects. |
| Write v1 as Story C | **Not done** | The title, abstract and contribution 1 still promise H1b at 5/50 MB plus a provisional 500 MB point. 0/76 runs are in, and the 500 MB seed-0 runs failed. |
| Call H1b "verb-final in head-initial grammar" (R1 L1) | **Partly fixed, and new problem** | The headline is narrower. The variant also center-embeds clausal complements, so the Persian analogy is wrong (R1 C1). |
| Dev-best beside final | **Fixed in design, values pending** | §4.2 says final and dev-best agree within 0.004 on the Bible counterfactuals. |
| Compare H1b with Arzt at the same size (R3 T2) | **Fixed in text** | §3.2. The Fig. 1 overlay is still a note. |
| Inferential target / parse-noise bound (R3 T1) | **Fixed, one caveat** | §3.1. The power sentence uses the Bible seed SD (1.45M) for UN 10M models. |
| Plan for a low-powered H1/H2 (R3 T3) | **Fixed** | Contribution 3 "can only bound". |
| Interim looks disclosed (R3 T4) | **Partly** | App. L has an interim-looks paragraph. The Dec 22 deviation and what had been seen are missing (C1 of R3). |
| CI levels (R3 T5) | **Fixed** | Table 1 caption. Fig. 2 still mixes 95% Welch and 90% TOST intervals (R3 m4). |
| Ranking = translations (R1 L2) | **Partly** | G3 = 0.402† is visible only in App. B.2. New: an unsupported "nearly script-neutral" claim (R1 M2). |
| Not-coded missingness (R1 L3) | **Partly** | There is a Limitations sentence. B.5 is still a placeholder. |
| Epistle genre (R1 L5) | **Fixed** | App. D. |
| Compute TBD (R2 S6) | **Open** | Intro "[TBD: total runs and compute hours]". |

## 2. Reviewer 1: linguist (typology and syntax)

**Summary.**

- The paper tries to separate grammar from data with three designs: a scale relinearization of UN English (H1b), single-feature Bible edits (H2b, H4), and a descriptive 50-language ranking (H1–H3).
- Since REVIEW3 the framing has improved a lot.
- But no causal result exists yet. The H1b variant, the 70% parser threshold, and several language codes and transform descriptions don't support the typological reading the paper gives them.

**Strengths.**

- The design is the right answer to the content confound. The registration and deviations log are exemplary, and the parser-agreement rule really demotes variants (consistent head-final 64.8%, Hindi SVO/VSO).
- The Turkish fusionalizer is careful: a bijective table, a round-trip check, and gold-tree coverage on IMST and BOUN.
- Hindi romanization is lossless, and identity copies come within 0.005 log2 of the natural texts.
- The Limitations are honest ("no edit turns English into an SOV language").

### Critical

**C1. H1b is not "verb-final order in an otherwise head-initial grammar".**

The verb-final rule moves everything after the verb except coordination and punctuation, including `ccomp` and `advcl`. The `mark` stays at the front of its clause (`reorder.py:163-202`). Run on a gold tree, "He said that the king gave the man a house in the city because he loved him" becomes "*He that the king in the city because he him loved the man a house gave said*".

OV languages with initial subordinators put finite complement clauses after the verb. Persian *ke*-clauses, Hindi *ki*-clauses and German *dass*-clauses all do this (Dryer 1980; Hawkins 1994). Several claims therefore fail for any sentence with a clausal dependent:

- the defence "rare but attested, Persian being one example" (p. 2);
- "each transform produces a pattern that some natural language uses" (App. C, p. 31);
- "If the SOV penalty … is a property of word order, it should appear here and track the natural-language gap" (p. 2), which confounds verb position with center-embedding.

The fix needs no runs. Narrow the claim, and split the registered changed/unchanged decomposition by whether the clause had a postverbal clausal dependent, as exploratory analysis.

### Major

**M1. The parser threshold is decided by noise, and the UN text is outside the parser's validation domain.**

- Verb-final passes at 70.2% on about 1,389 changed EWT dev sentences (`results/counterfactual/ud_parser_check.md:16`). The binomial SE is 1.2 pp, so 70% sits within noise.
- `sov_case_pron` already flipped from 69.5% to 70.1% between parser runs (`DEVIATIONS.md:18`).
- EWT dev sentences average about 12.6 words. UN lines average about 29.5 tokens (App. A.2.3). Agreement falls with length, so the 70.2% and the 21.5% parse-noise share are optimistic for UN text.
- The UN hand-check is still `[TBD]` (p. 46), and Table 9 omits the H1b primary variant.
- A.4.3 (p. 23) says "the identity control absorbs that effect", while App. D (p. 33) says it "does not remove errors specific to a transform". App. D is right.

**M2. The claims still don't separate grammar from translation and script.**

- G3 = 0.402† against a 0.20 threshold appears only in App. B.2.
- B.6's "We read BPE rankings as nearly script-neutral" rests on arb-latn and uig-latn. Both are one-to-one transliterations of fully vowelled texts, so they test encoding, not orthographic depth or logography.
- The 5-gram deficit is attributed to "large-inventory scripts", yet Korean is coded "alphabet" (Table 3).
- "Translation choice explains most of each" (p. 25) is a causal claim with no test behind it.

**M3. Variety codes and the coding procedure.**

- App. F (p. 37, `B_languages.tex:87`) says texts are coded "for their variety's own code: South Bolivian Quechua (quh) as quy, Eastern Bolivian Guarani (gui) as gug". In ISO 639-3, `quy` is Ayacucho Quechua and `gug` is Paraguayan Guaraní, so these are other languages' codes.
- Guarani's features come from WALS "gua" (Paraguayan), and Guarani is the rank-1 language in the interim.
- Caribbean Javanese is coded with Javanese values.
- The text now describes one linguist plus that linguist's review of a language model's answers, which is correct. Phrases like "values on which the two agreed" still imply independent double coding, and they should not.

**M4. Some transform labels claim more than the transforms do.**

- `relcl_pre` and consistent head-final keep relative pronouns clause-initial ("She did not see *who came the woman*", Table 8). Prenominal relatives essentially never use relative pronouns (Downing 1978; Keenan 1985), so these variants do not "mirror Hindi or Turkish" (p. 2).
- Hindi "prepositions" and head-initial (a confirmatory Holm member) also front case clitics, which amounts to case prefixation, a rare pattern.
- Fusionalized Turkish has 329 portmanteaux with no syncretism or inflection classes. Call it "cumulative exponence", not "fusional morphology".

**M5. Interim results are handled loosely.**

- "52 of 50 languages" (abstract, intro, §4.3) counts the two script controls.
- B.6 quotes the stale 29-language snapshot ("Odia second of 29"); Odia is 10th of 50 now.
- The interim H1 estimate, +0.092, flips to −0.072 when morphology is added and to −0.006 without the not-coded languages. 11 of 18 SOV languages are agglutinative, so say now how that collinearity will be read.
- Every edit costs something (SOV +0.039, postpositions +0.034, harmonic VSO +0.022), so "supported" must never be glossed as "no cost".

### Minor

- Table 8 shows identical output for `eng-cf-sov` and `eng-cf-xov`, and it labels xov "expl." although it is the H1b primary.
- The name `eng-cf-head_final` is easily confused with `consistent_head_final`.
- A.4.3's fusion description ("case-plus-number, person-plus-tense") conflicts with I.3.
- "18 families" counts "constructed".
- The title says "Learn Fastest".

**Scores.** Soundness 2, Presentation 3, Significance 3, Originality 3. **Overall 3** as submitted, or 4–5 if H1b lands and C1/M1 are fixed. Confidence 4.

**Questions.**

1. What share of UN sentences have a postverbal `ccomp`, `advcl` or `xcomp`?
2. What is the parser agreement for EWT sentences over 25 words?
3. Which Guarani and Quechua grammars underlie the coded values?
4. Are the Arabic and Hebrew Bibles fully vowelled?
5. Will "supported" verdicts be reported together with "different from zero (+x%)"?

## 3. Reviewer 2: ML scaling and tokenization

**Summary.** The design is good and the registration unusually careful. The headline arm has no data ("0 of 76 registered runs in", p. 1). The only finished arm is descriptive, and it mostly reproduces a character 5-gram.

**Strengths.**

- The relinearization design, with identity and graded shuffle controls, is the right experiment for the content confound in Arzt et al.
- The paper is candid in its main text about data/repetition coupling, the checkpoint grid and model size.
- Seed noise is tiny (median SD 0.003).
- The 5-gram comparison and the CJK appendix are what round 3 asked for.
- The identity and dev-best diagnostics are useful.

### Critical

**C1. The headline has no evidence, but the framing still promises it.**

- The title asks "Which … Learn Fastest?".
- The abstract leads with H1b.
- Contribution 1 promises "a causal estimate … at 5 and 50 MB (and a provisional 500 MB point …)". STATUS shows 0/48 for 5/50 MB.
- Fig. 1 is "SIMULATED RESULTS".
- Both 500 MB seed-0 runs failed (stress test §3).
- "Learn Fastest" contradicts §4.2's own finding that normalized AUC "varies across runs by only about 3%, and the registered 2% speed margin is close to unreachable".

### Major

**M1. Causal estimates that already exist are hidden, while diagnostics from the same runs are reported.**

- §4.2 prints `[PENDING: H4 …]` but quotes the 0.005 and 0.004 checks.
- INTERIM has the costs: English SOV +0.039 (90% CI 0.036–0.042), VSO +0.022, postpositions +0.034. All are inside ±0.070 and all exclude zero.
- This is the paper's only causal word-order evidence. Report it as interim and say "equivalent within 5% and different from zero".
- §6 says the parse-noise control bounds parser error, but no Bible parse-noise variant exists. That control is UN-only.

**M2. The BPE Bible arm is complete (150 runs) but labelled provisional, and the H1 interim is withheld.**

INTERIM gives these H1 estimates:

| H1 analysis (SOV − SVO) | Estimate, log2 bits | Interval | Note |
| --- | --- | --- | --- |
| Primary | +0.092 | 90% CI [0.007, 0.176] | low-powered |
| Unadjusted | +0.106 | — | scored "refuted" |
| Char-5-gram refit | **+0.027** | [−0.046, 0.101] | — |

So the natural SOV gap in the Bible (about 6.5%, close to Arzt's 1 GB figure) is mostly visible to a 5-gram. This is the paper's most interesting cross-lingual finding, and it is absent.

**M3. Tokenizer and regime confounds are explained away too quickly.**

- "The cause is mostly the baseline and the units, not the network" (p. 6) conflicts with App. J's "Mandarin … overfits most".
- Recomputed from `results/bible/*/bpe/seed*/curve.jsonl`, the deficit against the char 5-gram falls at the dev-best checkpoint:

| Language | Deficit, final checkpoint | Deficit, dev-best checkpoint |
| --- | --- | --- |
| Mandarin | +0.041 | +0.020 (halves) |
| Japanese | +0.058 | +0.053 |
| Korean | +0.047 | +0.035 |
| Amharic | +0.035 | +0.023 |

- One 4,096-token vocabulary for every script builds a tokenizer-adequacy term into the ranking.

**M4. "Byte rankings as script-loaded" (B.6) is confounded with convergence.**

- Byte runs in multi-byte scripts are still improving between epochs 36 and 40 (dev, log2): Greek 0.020, Odia, Bengali, Hindi and Russian about 0.011–0.012.
- Latin-script runs have stopped: German and Spanish 0.004, Portuguese and English 0.000.
- About 0.79M of the 1.61M byte-model parameters are the 6,144-position table, which mainly long multi-byte verses reach.
- So "script cost tracks log bytes per character (r = 0.94)" may partly measure under-training.

**M5. The scale axis is mostly a repetition axis at the top.**

- With 10, 10 and 2 epochs, tokens seen grow 1:10:20, so 500 MB adds only twice the training of 50 MB.
- The first UN runs already overfit at 5 MB. For `un-5mb/arb`, the dev minimum is at epochs 8, 7 and 8 of 10, and the final checkpoint is about 0.8% above it (spot-checked by the editor from `curve.jsonl`).
- "A 100-fold range of data" (§2) should say "unique data".

**M6. G3 is failing, and the paper doesn't say what that means.** App. B.2 prints 0.402† against a 0.20 threshold with no comment. The registered rule is "If G1a or G3 fails, we generate the full 50-language corpus". The main text needs one sentence on this.

### Minor

- The abstract shows "[† Provisional: interim, 52 of 50 languages.]".
- Fig. 7's embedded title says ρ = 0.743, but the caption says 0.72†, so the image is stale.
- Fig. 1's y-axis says "per document", but its caption says "per held-out UN sentence".
- Fig. 2's caption mentions Hindi and Turkish bases, but only English rows are shown.
- The intro and App. H still have TBDs.
- B.6 uses the 29-language snapshot.

**Scores.** Soundness 2, Presentation 2, Significance 2, Originality 3. **Overall 3**: 2 if it is posted with placeholders, 4 with H1b at 5/50 MB plus the fixes. Confidence 4.

**Questions.**

1. Will v1 ship with any H1b result? If not, what is the claim?
2. Does 5 MB H1b use dev-best or final checkpoints, given that UN runs overfit by epoch 8?
3. Can byte checkpoints give per-position loss, to separate the position table from script cost?
4. If G3 fails, does the synthetic arm run before v1?

## 4. Reviewer 3: statistician

**Summary.** No registered test has a verdict in this draft. The framing of inference and the marking of provisional numbers have improved. The remaining issues are:

- an undisclosed post-tag deviation;
- verdict wording that will mislead once the paragraphs fill in;
- the H4 speed measure;
- interim gate values that preview verdicts.

**Strengths.**

- Provisional marking is systematic: daggers, `\pending`, and the SIMULATED stamp.
- The inferential target ("this corpus, this parser and this rule set") is stated.
- The Holm family is fixed at 7, and a missing member counts as p = 1, which is conservative and correct.
- `integrate_results.py` adds "Equivalence … is not the absence of an effect" when a CI inside the bounds excludes zero.
- §4.2 reports the H4 measurement limit beside the registered rule without changing it.

### Critical

**C1. The Dec 22 deviation is undisclosed, and the paper claims completeness.**

The paper says "Three changes followed the freeze commit … Results seen: none, in all three" (App. L) and "every deviation is reported here". `DEVIATIONS.md:7` (Dec 22) is missing. That row:

- fixes the Holm family at n = 7, with "refuted" requiring all 7;
- makes H1b need all three sizes;
- redefines G2 completeness and the failed-run rule;
- discloses that the frozen code refits a singular model only when the family SD is at the boundary.

Its "seen" column says interim G1a and an exploratory H1 estimate had been seen. The stress test (01:40 UTC) had also looked at counterfactual speed data and predicted that H4 would come back "refuted", and that look is not listed, although one of the changes governs when H4 can be refuted. A.4.2 still states "If a fit is singular, it is refitted without the family term" without saying what the code does.

### Major

**M1. The paper's generated text and the interim disagree.**

- The 02:03 STATUS says "H1/H3/H4: pending (no verdict yet)".
- The 03:17 INTERIM, on the same 428 runs, returns H1 inconclusive (low-powered), H3 inconclusive and H4 inconclusive.
- The G values and ρ match. This points to the confirmatory R step failing in the 02:03 build (the stress test §6 reports such a failure), not to new data.
- Regenerate, and record which build the paper uses.

**M2. "Refuted" overstates what the rule establishes.**

- The registered rule requires the 95% CI to exclude zero and the estimate to lie outside the bounds. It does not require the CI to lie beyond ±0.070.
- The template text "the difference was ⟨pct⟩ (… 95% CI ⟨lo, hi⟩), outside the ±5% bounds, so H1 is refuted" (`scenarios/h1.md:60-62`) reads as "the effect is at least 5%".
- The interim unadjusted H1 secondary is "refuted" with 95% CI [0.028, 0.185].
- The prereg gives secondaries no verdicts, yet INTERIM labels about ten refits per hypothesis.
- The inconclusive template's "90% CI ⟨lo, hi⟩ … compatible with no difference" contradicts itself on the interim numbers: [0.007, 0.176] excludes zero at 90%.

**M3. H4 speed cannot be read as speed.**

- The 2% margin is about two-thirds of the available range.
- Step 1 allows endpoints to differ by up to 5%. Step 2 divides by the endpoint. So endpoint shifts leak into ΔAUC.
- For SOV, the Holm CI is [−0.006, −0.003] ("faster") while the final cost is +0.039. Signed prediction 1 therefore reads "not supported" for what is a level shift.

**M4. Interim gate values preview verdicts.** B.2 prints "G3 … 0.402†" (from 4 of 8 languages, with no registered bootstrap CI) beside a pending verdict. B.6 adds "… so G3 may fail". G1a 0.945† is shown the same way.

**M5. Under the singular-fit rule, the refit is still singular.** The boundary term is the seed-within-language intercept, so dropping `(1|family)` does not remove the singularity and can understate the SE. Report the language-means wild cluster bootstrap (95% CI [−0.011, 0.193], p 0.112) beside the primary.

### Minor

- "52 of 50".
- The "about 3%", "0.005" and "0.004" in §4.2 carry no dagger.
- The seed-SD power sentence (p. 48) uses Bible 1.45M models to argue for UN 10M-model power.
- Fig. 2 shows 95% Welch CIs against a TOST band that uses 90% LMM and Holm intervals.
- A.4.2 omits space separation from the writing block.
- H2b's secondary is described as "lemma-based"; the prereg says a "hash of its written stem".
- "Most of the ordering is visible to a 5-gram" rests on ρ = 0.72 (about 52% shared rank variance), so "much" is accurate and "most" is not.

**Scores.** Soundness 3, Presentation 3, Significance 2, Originality 3. **Overall 4**, conditional on C1 and M2. Confidence 4.

**Questions.**

1. Was the stress test's counterfactual look before the Dec 22 change making "refuted" need all 7?
2. Why did the 02:03 build return no confirmatory output?
3. Will secondaries get verdict words?
4. Is the H4 SESOI on per-verse or run-level AUC, and of what identity value?

## 5. Ranked fixes that need no new training runs

The order is by score gain per hour of work. The owner is the "Integrate results into the paper" thread unless marked otherwise.

1. **Rescope the title, abstract and contributions to what v1 can show** (R2 C1, R3 M3, R1 minor).
   - Drop "Learn Fastest". Suggested title: "Same Content, Different Grammar: Isolating Word-Order Costs from Data in Small Language Models".
   - Make contribution 1 conditional on H1b data. Say in the abstract that the scale runs are not finished, and that the 500 MB seed-0 runs failed and are being rerun.
   - Remove learning speed from the abstract's claims, or add "which our checkpoint grid cannot resolve".
2. **Describe the H1b variant exactly** (R1 C1, verified in code).
   - Replace "only the verb moves to the end of its clause" and "rare but attested, Persian being one example" with: "a rigidly verb-final copy in which objects, obliques and clausal dependents, including complement clauses that keep their initial complementizer, precede the verb; natural OV languages, Persian included, usually place such clauses after the verb, so H1b tests rigid verb-finality in an otherwise head-initial grammar, not the SOV type."
   - Delete "and track the natural-language gap".
   - Correct App. C's "each transform produces a pattern that some natural language uses".
   - Register as exploratory (DEVIATIONS row, no rule change) a split of the H1b effect by whether the clause had a postverbal clausal dependent. The registered changed/unchanged decomposition already has the parse metadata.
3. **Disclose the Dec 22 deviation** (R3 C1).
   - Rewrite App. L to say "Four changes followed the freeze commit". Add (d): the Dec 22 alignment of code with the registered text. List what had been seen: interim G1a, an exploratory H1 estimate, and the exploratory counterfactual curves in the Dec 22 stress test. State that no change depends on the direction of those values.
   - Fix A.4.2 to describe the singular-fit refit as the code does it.
   - Remove "every deviation is reported here" unless it becomes true.
4. **Regenerate from the 03:17 interim and fix the counters** (all three reviewers).
   - Find out why the 02:03 build had no confirmatory output; this is for the results-pipeline owner.
   - Mark the BPE arm complete.
   - Replace "52 of 50 languages" with "50 languages plus two script controls".
   - Replace B.6's 29-language snapshot with current numbers.
   - Regenerate Fig. 7, which has a stale ρ in the image.
   - Close the intro and App. H TBDs.
5. **Fix the verdict wording in the scenario templates** (R3 M2, R1 M5, R2 M1).
   - "Refuted": "the estimate, ⟨pct⟩, lies outside the ±5% bounds and its 95% CI ⟨lo, hi⟩ excludes zero, so H1 is refuted under the registered rule; the interval still includes effects below 5%, so the data establish a nonzero difference, not one of at least 5%."
   - "Supported", whenever the CI excludes zero: always add "and different from zero (+x%)".
   - "Inconclusive": quote the 95% CI in the clause about zero.
   - Report secondaries as estimates with CIs and no verdict words. These templates are in `paper/scenarios/`; edit them through `integrate_results.py`, not by hand.
6. **Report the interim evidence that exists, marked interim** (R2 M1/M2, R1 M5).
   - In §4.2: "Interim, 5 seeds: SOV English costs +0.039 log2 bits (90% CI 0.036–0.042, +2.7%), VSO +0.022 and postpositions +0.034; each is inside the ±5% margin and different from zero. Because even the harmonic VSO costs something, part of each effect may be a cost of editing; the Bible arm has no parse-noise control." Delete "the parse-noise control … bound[s] it" for the Bible arm.
   - In §4.3 report H1: +0.092 (90% CI 0.007–0.176, low-powered), +0.027 (−0.046 to 0.101) after the char-5-gram refit, and −0.072 with morphology added. Then: "the cross-language SOV gap at this scale is largely surface statistics and collinear with agglutination."
7. **H4 endpoint leak** (R3 M3). Add to §4.2: "Because step 1 allows endpoints to differ by up to 5% and normalized AUC divides by the endpoint, differences in final surprisal enter ΔAUC; the SOV edit's significant 'faster' ΔAUC accompanies a +2.7% endpoint cost and should not be read as faster learning." Log this in DEVIATIONS as a measurement note, with no rule change.
8. **Parser threshold, stated honestly** (R1 M1).
   - Add the xov row to Table 9.
   - Add: "Agreement for verb-final is 70.2% (binomial 95% CI about 67.8–72.6%; EWT sentences average 12.6 words against about 29.5 in UN text), so its confirmatory status is marginal, and both agreement and the 21.5% parse-noise share are upper bounds for UN text."
   - Replace A.4.3's "the identity control absorbs that effect" with "does not absorb transform-specific parser errors; the parse-noise control bounds them (UN arm only)".
9. **Gate values and G3** (R2 M6, R3 M4). These two reviewers pull in opposite directions; this resolution satisfies both.
   - Print G1a and G3 as "incomplete (k of 8 languages)", with the registered 95% bootstrap CI if one is printed at all.
   - Delete "so G3 may fail".
   - Add one main-text sentence that a second translation moves verse-level profiles almost as much as changing language. Use the translation-fingerprint text (PR 169), and point to the appendix.
10. **Language codes and coding procedure** (R1 M3).
    - Rewrite App. F as "released under a related code because the variety lacks one in our pipeline: South Bolivian Quechua (quh) under quy (Ayacucho), Eastern Bolivian Guarani (gui) under gug (Paraguayan), Iñupiaq (esk) under ipk; Guarani features are taken from Paraguayan Guaraní (WALS gua) and are approximate."
    - Describe coding as "coded by one linguist, checked against a language model's answers; not independent double coding".
11. **Tokenizer and byte claims** (R2 M3/M4, R1 M2).
    - Replace "the cause is mostly the baseline and the units, not the network" with "part units (a 4,096 byte-level BPE spends merges assembling characters), part overfitting: at the dev-best checkpoint Mandarin's deficit halves".
    - In B.6, change "script-loaded" to "script-loaded or under-trained", with the epoch 36–40 drops and the 0.79M-parameter position table.
    - Replace "nearly script-neutral" with "lossless re-encoding of a fully vowelled text costs BPE about 0.02; this does not test orthographic depth or logography".
12. **Transform labels** (R1 M4).
    - Table 7: "relative clause before noun, relative pronoun kept (unattested combination)".
    - Hindi head-initial: "adpositions and case clitics fronted (case prefixes are rare)".
    - H2b: "cumulative exponence", not "fusional morphology".
    - Remove "mirror Hindi or Turkish".
13. **Scale axis** (R2 M5).
    - Add to §3.2: "Tokens seen grow 1:10:20 across the three tiers, so 500 MB adds only twice the training of 50 MB; at 5 MB the models overfit before epoch 10, and we report dev-best estimates beside final ones."
    - Change "100-fold range of data" to "100-fold range of unique data (20-fold in tokens seen)".
14. **Minor items.**
    - Fig. 1's y-axis unit.
    - Fig. 2's caption (only English rows; 95% Welch vs 90% TOST).
    - Add daggers in §4.2.
    - Change "most" to "much" (ρ = 0.72).
    - Add space separation to the A.4.2 writing block.
    - Use "hash of its written stem" for H2b's secondary.
    - A.4.3's fusion description.
    - "18 families" includes "constructed".
    - The power sentence should not use Bible SD for UN models.

### Where the incoming exploratory texts go

All are labelled exploratory, which is correct. None belongs in the main text beyond one sentence.

| Analysis | Placement | Notes |
| --- | --- | --- |
| Translation fingerprint (PR 169) | **Most important.** Appendix beside G3, plus one sentence in §4.3 or Limitations (fix 9). | 7 of 8 G3 pairs also differ in style. The "Indonesian 0.07" figure is char-5-gram (BPE row n/a). |
| Ranking stability (PR 166) | Appendix, plus one §4.3 sentence. | It must say "robust to verse sampling, seeds, training time and recipe, but not to the choice of translation (G3)", or it contradicts G3. Call the 1,092/1,225 resolved pairs unadjusted. Note that Fig. 4's intervals are seed-only. |
| Llama robustness (PR 168) | App. B.4, generated by the pipeline, not pasted. | State the n and seeds (INTERIM has 7 languages, the text 10; one seed). Llama is 0.028–0.052 better in every language with fewer parameters, so say the GPT-2 setup is not efficient. |
| Content share (PR 167) | Appendix only. | Drop the intro sentence "how little room language leaves", because variance shares are not comparable to the SESOI. The verse share is mostly length, and the char 5-gram gives the same split, so it is a property of the text. The useful number is the 2.8% language share. State that the verse bootstrap ignores language clustering. |
| Stress test | Internal. | Its "equivalent and nonzero" point goes into fix 5. Disclose the failed 500 MB runs (fix 1). |

## 6. Editor's verification notes

I checked these reviewer claims against the repo before ranking the fixes:

- **R1 C1 (center-embedding):** `reorder.py:163-202`. `VERB_FINAL_STAY` excludes `ccomp`/`advcl`, `mark` is in `FORWARD_RELS`, and the docstring lists "clausal complements" among the moved material. Confirmed.
- **R3 C1 (deviation):** `DEVIATIONS.md:7` is dated 2026-12-22. `D_gate_and_prereg.tex:117-123` says "Three changes … Results seen: none, in all three". Confirmed.
- **"52 of 50":** in the abstract, intro and §4.3 of the built text. Confirmed.
- **Char-5-gram H1 refit +0.027 [−0.046, 0.101]:** `INTERIM.md:189`. Confirmed.
- **Failed 500 MB seed-0 runs:** reported in the stress test §3 from PROGRESS.md at 23:39 UTC Dec 21. Not re-checked against the live queue; this needs a check by the Bible-arm thread.
- **UN 5 MB overfitting:** `results/un-5mb/arb/bpe/seed{0,1,2}`. Dev minimum at epochs 8, 7 and 8; final about 0.8% above. Confirmed.
- **Variety codes:** `B_languages.tex:87`. Confirmed.
- **Not checked by the editor:** R2's dev-best deficits and byte late-epoch drops, and R1's sentence-length figures. Both reviewers recomputed these from `results/` and the paper, and they are plausible but unverified here.
