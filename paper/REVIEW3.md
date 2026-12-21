# Internal review, round 3: "Same Content, Different Grammar"

Mock NeurIPS review, written Dec 21, 2026 (22:45 UTC), of `main` at `f1320a5`: the draft in
`paper/sections/`, `prereg/`, `configs/`, and, for the first time, real registered results: 100
finished Bible-arm runs (29 languages under BPE, mostly 3 seeds; 6 languages under bytes) and the
complete character and byte 5-gram baselines (88 directories each). No UN, H1b or counterfactual
run has finished yet.

Three reviewers, written independently: **R1** a linguist (typology and syntax), **R2** an ML
scaling researcher, **R3** a statistician. Severity: **Critical** = a reviewer would argue for
rejection on it. **Major** = will be raised and needs an answer in the paper. **Minor** = fix before
posting. Section 5 ranks the fixes that raise the score most and need **no new registered runs**
(text, existing checkpoints, or exploratory analysis of runs already on `main`).

> **The numbers in section 1 are an exploratory interim look** at runs already on `main`
> (computed directly from `results/bible/*/curve.jsonl` and `results/bible-ngram-char/`). They do
> not change the registered plan. Final numbers come only from `scripts/analyze.py` once each arm is
> complete. Section 1 is here because the first real data answers some open review questions and
> raises new ones.

## 0. Verdict

The design survived two rounds of review and the registration is now tagged, which a reviewer will
credit. The first real data brings both good and bad news. The good news is that run-to-run noise is
about ten times smaller than the registration feared (median seed SD 0.003 log2 bits), so H1b and H4
are well powered. The bad news for the descriptive arm is that the 1.45M-parameter Bible models
are worse than a character 5-gram for Mandarin, Japanese and Korean. They rank languages almost the
way the 5-gram does (Spearman 0.80), and BPE models peak at epoch 14 to 36 of 40 while byte models
are still improving at epoch 40. A scaling reviewer will read the Bible arm as "compression by a
model too small to be an LM" unless the paper shows the n-gram comparison itself and explains it.

The headline (H1b) still has no result. 500 MB seed 0 needs about 34 hours of chained hosted runs
launched at 22:19 UTC tonight, so arXiv v1 will carry at most 5 and 50 MB plus one provisional
500 MB seed (Story C in `paper/scenarios/stories.md`).

| Reviewer | Soundness | Presentation | Significance | Originality | Overall (1–6) | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| R1 linguist | 3 | 3 | 3 | 3 | 4 (borderline accept) | 4 |
| R2 ML scaling | 2 | 3 | 2 | 3 | 3 (borderline reject) | 4 |
| R3 statistician | 3 | 3 | 3 | 3 | 4 (borderline accept) | 4 |

**Meta-review:** borderline, about 4 out of 6 on average (round 2: 3, 3, 4). The fixes in section 5
are all text or exploratory analysis of existing runs. Done together, they should move R2 to 4 and
R1 and R3 toward 5, if H1b comes back clean at 5 and 50 MB.

## 1. What the first 100 runs show (exploratory interim look)

| Quantity | Value (29 BPE languages, final checkpoint) | Why it matters |
| --- | --- | --- |
| Seed SD of mean log2 bits/verse | median 0.003, max 0.012 (Thai) | Prereg said H1b needs SD ≲ 0.03. It is 10× below that, so the power worry is gone. |
| Spread across languages | SD 0.117 log2, range 7.56 (Korean) to 8.06 (Burmese), about 41% | Large relative to the 0.070 SESOI. |
| Residual SD after log test bytes only | 0.096 | Already above the registered 0.07 "low-powered" line before the writing block. H1/H2 will probably be labelled low-powered. |
| r(log2 bits, log test tokens) | 0.71 (bytes: 0.56) | Tokenizer fertility explains about half the spread. |
| Neural BPE − char 5-gram (log2) | −0.37 (Javanese) to **+0.06 (Japanese), +0.05 (Korean), +0.04 (Mandarin)** | The neural model loses to a 5-gram on all three CJK languages. |
| Spearman(neural BPE, char 5-gram) over languages | 0.80 | The ranking is mostly what a 5-gram already sees. |
| BPE best-dev epoch | 12–36 of 40; final is 0.000–0.020 log2 above best (Mandarin 0.020, Korean 0.012, Azerbaijani 0.011) | BPE runs overfit, by different amounts per language. |
| Byte best-dev epoch | 36–40 of 40 | Byte runs are still improving at the end, so BPE and byte models are in different training regimes. |

## 2. Reviewer 1: linguist (typology and syntax)

**Summary.** A careful, unusually well-registered study. The causal design (relinearizing one corpus)
is the right answer to the content confound in cross-language comparisons. My concerns are about what
the manipulated variants represent, and whether the Bible ranking says anything about grammar at all.

**Strengths.** Content-parallel evaluation with total bits per verse. Honest treatment of H1/H2
power. A parser-agreement threshold that actually moves transforms to exploratory. Coding
sensitivity refits.

**L1 (Major). The headline variant is a rare, disharmonic type, and the paper should say so once,
plainly.** Verb-final order with prepositions (X-O-V with English PPs and NP order) is OV&Prep, one of
the rarest combinations in WALS 95A (on the order of a dozen languages, against several hundred
OV&Postp). The natural SOV languages behind the Arzt et al. gap are overwhelmingly OV&Postp. The
consistently head-final variant, which would be the typologically natural one, is exploratory
because of its 64.8% parser agreement. So H1b tests *verb position in an otherwise head-initial
grammar*. That is a fine and novel question, but the abstract and introduction call it "the order
type of Hindi, Turkish or Japanese". *Fix:* say "verb-final clause order in an otherwise
head-initial language" in the abstract and introduction. Note that OV&Prep is attested (Persian, which
is in the Bible sample), and present consistent head-final as the descriptive companion with its
parser caveat in the same figure.

**L2 (Major). The Bible ranking is a ranking of translations.** Bits per verse correlates 0.71 with
the number of tokens per test set and 0.80 (Spearman) with a character 5-gram. A verbose
translation needs more bits for the "same" content regardless of grammar. The draft frames RQ1 as
"languages differ", but nothing yet separates translation verbosity from language. *Fix:* in §7.3,
lead with the neural-minus-5-gram outcome (already registered as a secondary) as the quantity that
can say something about learnability beyond surface statistics. Report G3 (translation noise) next to
the spread, not in the gate subsection. Cite Mielke et al. explicitly as the expected outcome.

**L3 (Major). Missingness is coded as a typological value.** In H3, `politeness_pronouns` is "not
coded" for 16 languages and `evidentiality` for 20, so the pragmatics block partly measures
documentation coverage. Coverage tracks family and resource level. The same holds for
adposition order (14) and relative-clause order (12) in the syntax block. A typologist will say the
H3 block comparison is not interpretable for pragmatics. *Fix:* state the counts in §6. Add an
exploratory H3 refit that drops features coded for fewer than 40 of 49 languages, and say in
Limitations that the pragmatics block is mostly a missingness indicator.

**L4 (Minor).** The comparison with Arzt et al. mixes metrics (their bits per English character at
125M parameters vs our bits per verse at 10M). The planned overlay in Figure 0 needs a caption
sentence saying the model sizes differ by 12×. The SESOI (half of their 1 GB gap) should be
motivated by the size of effect expected *at 5–500 MB*, where their own gap is smaller (see R3-T2).

**L5 (Minor).** Test books are all epistles and train is mostly narrative. Translation registers
differ more in epistles (Pauline syntax is where translators paraphrase most). One sentence in
Limitations.

**Scores:** soundness 3, presentation 3, significance 3, originality 3, overall 4, confidence 4.

## 3. Reviewer 2: ML scaling

**Summary.** The question is good and the scale counterfactual is the right experiment. But the
Bible-arm models are too small and in mixed training regimes for their cross-language numbers to be
read as properties of language learning, and the scale axis conflates data size with epochs.

**S1 (Critical for the Bible arm). The neural models lose to a character 5-gram on CJK and beat it
elsewhere by only 3–23% fewer bits.** With 1.45M parameters (0.79M outside embeddings) and a
4,096-entry BPE vocabulary, the CJK tokenizers produce long, rare units: 4.6 (Mandarin), 6.1
(Japanese) and 6.4 (Korean) bytes per BPE token against 4.1 for English (`data/bible/covariates.csv`),
with Han inventories of 2,161 (Mandarin) and 1,521 (Japanese) character types competing for the same
vocabulary. A character 5-gram in these scripts spans two to three words, so it is a much stronger
baseline there than in alphabetic scripts. Whatever the cause, the deficit lands on exactly the
languages (SOV Japanese and Korean, isolating Mandarin) that the typological tests care about, and
it is not yet explained anywhere in the draft. *Fix (no new runs):* (a) put the 5-gram line in the
main ranking figure and the neural-minus-5-gram column in the main results table; (b) report BPE
bytes per token, vocabulary used and character-type counts per language (all already in
`covariates.csv`) next to the deficit, and say which explanation the data favour; (c) compare against
byte runs for Mandarin and Japanese when they land (already in the plan); (d) say in §5 that the
Bible arm measures learning at the 1M-parameter, 1 MB scale, where a 5-gram is competitive.

**S2 (Major). BPE and byte models sit in different regimes, so every BPE-vs-byte comparison is
confounded with convergence.** BPE runs reach their best dev score between epochs 12 and 36 and then
overfit (by up to 0.020 log2 for Mandarin). Byte runs are still improving at epoch 40. The H2
secondary (does the gap shrink under bytes), G1b, and the byte column of H2b all compare an overfit
model with an under-trained one. The overfitting is also language-dependent (0.000 to 0.020), which
adds non-grammatical variance to H1–H3. *Fix:* report the registered dev-best secondary next to
final in every table. State the asymmetry in §5. Treat BPE-vs-byte differences as exploratory
regardless of their registration status.

**S3 (Major). The scale axis changes data size and the number of epochs together.** At 5 MB the 10M
model sees each document 10 times; at 500 MB it sees each twice. The slope over log data size
therefore mixes "more unique data" with "less repetition". *Fix (existing checkpoints):* add an
exploratory panel comparing variants at matched tokens seen. The 500 MB curve at the token
count where the 50 MB run ends gives a same-compute, different-repetition point. Report tokens seen
and dev-best epoch per size in the H1b table.

**S4 (Major). The headline will be provisional at posting.** The 500 MB seed 0 run (34 h, chained)
started at 22:19 UTC Dec 21, the 50 MB runs take about 16.5 h each, and the 40M capacity arm has no
slot before Dec 24. *Fix:* write v1 for Story C now. Make the abstract's headline sentence about 5
and 50 MB, mark 500 MB as one seed, and remove "and whether it grows with data" from the abstract
unless the slope CI excludes zero. Drop the 40M arm from the contributions list for v1.

**S5 (Minor). The speed metric absorbs overfitting.** Normalized AUC divides by the final value. For
BPE runs whose curve rises after the dev minimum, the "speed" partly measures overfitting. *Fix:* the
exploratory sensitivity from round 2 (speed from the 20% checkpoint, or AUC up to the dev-best
checkpoint) should appear beside H4.

**S6 (Minor).** Fill §5's \tbd (framework, throughput, total compute). With about 100 runs on
4-CPU runners, total compute is a selling point ("a $0 study"), so put it in the introduction.

**Scores:** soundness 2, presentation 3, significance 2, originality 3, overall 3, confidence 4.

## 4. Reviewer 3: statistician

**Summary.** The registration, equivalence framing and deviations log are well above the norm for
the venue. My concerns are about what the tight intervals actually generalize over, and about letting
verdicts carry claims that only estimates can carry.

**T1 (Major). With seed SD around 0.003, the intervals are about verses and seeds of one corpus, one
parser and one transform implementation.** Every H1b and H4 interval will be narrow, and every
TOST verdict will in practice be decided by the point estimate. The sources of uncertainty that
matter (which corpus, which parser, which relinearization rules) have n = 1. *Fix:* state the
inferential target in §6 ("this corpus, this parser, this rule set"). Put the parse-noise control and
parser agreement in the H1b row of Table 2 as a systematic-error bound next to the CI. Update the
power sentence in §3 with the realized SD (from "only if below about 0.03" to the observed value).

**T2 (Major). Passing TOST at 5 and 50 MB is not evidence against Arzt et al.** Their SOV gap is
about zero at 5 MB and grows toward 1 GB. A growth model therefore *predicts* sub-margin effects at 5
and 50 MB, so "supported at 5 and 50 MB" is consistent with both accounts. Only the 500 MB point and
the slope can separate them, and the slope is "descriptive with three sizes". *Fix:* in the results
and the scenarios, report each size's estimate against Arzt's gap at the *same* size (not against
their 1 GB value). Say explicitly which pattern would have distinguished the accounts and whether it
occurred. Lead with estimates and the slope CI, with verdicts second.

**T3 (Major). Plan now for H1/H2 being low-powered.** The residual between-language SD is already
0.096 after log test bytes alone, on 29 languages, against the registered 0.07 line. The rule will
almost certainly fire. *Fix:* follow the introduction's own authornote. Cut H1/H2 to one sentence in
the contribution list ("registered tests that can only bound…"), and move their results to one
paragraph plus the table row.

**T4 (Minor). Interim looks.** A rolling interim analysis ran on every results push. It changes no
decision, but say so in Appendix D, with a pointer to `scripts/interim.py`, before a reviewer asks
about optional stopping.

**T5 (Minor).** Table 2 mixes 90% CIs (TOST), 95% CIs (positive control) and one-sided 95% (H3).
Add a footnote saying why each level was chosen.

**Scores:** soundness 3, presentation 3, significance 3, originality 3, overall 4, confidence 4.

## 5. Ranked fixes (no new registered runs)

Ranked by expected score gain per hour. "Owner" is the kind of work involved; the paper-shortening
thread should merge text fixes into its cut rather than add length.

| Rank | Fix | From | Kind | Effort | Expected gain |
| --- | --- | --- | --- | --- | --- |
| 1 | Put the char 5-gram in the main ranking figure and table, lead RQ1 with neural − 5-gram, and explain the CJK loss (bytes per token, character inventory, strength of a CJK char 5-gram) | S1, L2 | Analysis (existing runs) + text | 2–3 h | R2 +1. Removes the most damaging reviewer sentence. |
| 2 | Rewrite abstract, intro and contributions for Story C: 5/50 MB headline, 500 MB one seed, no growth claim without a slope CI that excludes zero; drop the 40M arm and cut H1/H2 to a bound | S4, T2, T3 | Text | 1 h | Prevents overclaiming that reviewers punish hardest. |
| 3 | Describe the headline as "verb-final clause order in a head-initial grammar" (OV&Prep, attested in Persian); consistent head-final shown beside it with its parser caveat | L1 | Text | 30 min | R1 +0.5 |
| 4 | Report dev-best beside final in every table; state the BPE-overfit / byte-undertrained asymmetry; mark BPE-vs-byte contrasts exploratory | S2 | Analysis (registered secondary) + text | 1–2 h | R2 +0.5 |
| 5 | Compare each H1b size with Arzt et al. at the same size; lead with estimates and slope CI; state the inferential target (one corpus, one parser) and add the parse-noise bound to Table 2 | T1, T2, L4 | Text + table | 1 h | R3 +0.5 |
| 6 | Matched-tokens-seen panel across UN sizes from existing checkpoints | S3 | Exploratory analysis once UN runs land | 2 h | Answers "data vs epochs" before it is asked |
| 7 | H3 refit without sparsely coded features; state not-coded counts; Limitations sentence on pragmatics as missingness | L3 | Exploratory analysis | 1 h | R1 +0.25 |
| 8 | Update §3 power sentence with realized seed SD; fill §5 \tbd (framework, throughput, total compute) and put the compute total in the intro | T1, S6 | Text | 30 min | Presentation |
| 9 | Speed sensitivity (AUC to dev-best, or from 20%) beside H4 | S5 | Exploratory analysis | 1 h | Pre-empts a speed critique |
| 10 | Appendix D note on interim looks; CI-level footnote in Table 2; epistle-genre sentence | T4, T5, L5 | Text | 20 min | Minor |

**What not to do:** do not add new registered runs or retune the Bible recipe to beat the 5-gram on
CJK. That would be a post-tag deviation in the arm the paper now treats as descriptive. Report it
and explain it instead.

## 6. The story, after this round

The first data make the paper's planned story stronger. The cross-language Bible arm looks like
Mielke et al. (2019): surface statistics and tokenization explain most of the spread, and a 5-gram
gets most of the ranking. That is exactly why the causal arms are needed. Say this in the
introduction as a result, not as a caveat. The headline then reads: "Across 49 languages, rankings
track translation length and simple n-gram statistics. When content is fixed and only clause order
changes, the cost of verb-final order at 5 and 50 MB is [estimate], and [growth / no growth] at
500 MB (provisional)." That story survives any H1b outcome except a failed positive control.
