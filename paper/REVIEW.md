# Internal review: "Same Content, Different Grammar"

Mock NeurIPS/ACL review, written Dec 21, 2026, of the draft on `main` (commit e871ac2):
`paper/sections/`, `paper/positioning.md`, `prereg/PREREGISTRATION.md` plus the open
pre-registration PR #30, `prereg/DEVIATIONS.md`, `src/scdg/analysis/`,
`typology/data/features_coded.csv`, `data/bible/selection.csv` and the simulated report in
`analysis-preview/fake-report.md`. No results exist yet, so this reviews the design and the story
the paper is set up to tell. The numbers below come from those files; check them again after any
data or coding change.

Severity: **Critical** = a reviewer could reject on it as designed. **Major** = will be raised and
needs an answer in the paper. **Minor** = fix before posting.

## 1. Summary as a reviewer would write it

The paper trains ~2–3M-parameter GPT-2 models from scratch on the New Testament in 50 languages
(49 for confirmatory tests), on verse-intersected parallel text, and scores total bits per held-out
verse. Pre-registered equivalence tests ask whether SOV vs SVO (H1) and agglutinative vs fusional
(H2) differ by under 5%, whether the writing-system block explains more variance than grammar (H3),
and whether single-feature counterfactual edits of the English and Hindi Bibles change learning
speed when endpoints converge (H4). H1b, added in PR #30, relinearizes UN English to SOV at
5/50/500 MB to test the SVO advantage reported by Arzt et al. (2026). A gate decides whether to
generate a synthetic corpus.

**Strengths a reviewer will credit:** pre-registration with TOST and a stated SESOI; an identity
control for parser noise; the information-preserving vs lossy split; verse random effects and
family structure; candid "known weaknesses" sections; released code and per-checkpoint metrics.

**Likely verdict today:** borderline (4–5 out of 10 at NeurIPS; 3/5 at ACL). The main reasons are
below. The design can test less than the framing promises: the cross-language tests are
under-identified, the main confound (text length and script) is likely to dominate every
cross-language result, and the one test that addresses the headline question (H1b) has no positive
control.

## 2. Does the story hold?

The draft's story is "hold content fixed and see whether grammar still makes languages harder."
Given the design, the most likely outcome is:

- RQ1/H3: big between-language differences that track byte premium and script (H3 supported). This
  is close to what Mielke et al. (2019) and Arnett & Bergen (2025) already report, so it is not new
  on its own.
- H1 at ~1 MB: no SOV penalty, or inconclusive. Arzt et al. predict exactly this at 5 MB, so it
  adjudicates nothing (positioning.md already says so).
- H2: inconclusive by construction (see C2).
- H4: supported almost automatically (see M5).

That paper reads as "writing system matters, grammar doesn't, at 1 MB", which reviewers will call
incremental. **The novel, defensible contribution is causal:** H1b (does a fixed word-order change
cost more as data grows 100×, with content and model fixed?) and the effect sizes of the
counterfactual transforms. **Recommendation:** make the paper about causal effect sizes of grammar
at fixed content across scale. Present the 50-language Bible arm as the descriptive and
correlational backdrop, with H3 framed as "how much of cross-language difficulty is text length",
and use the SOV/SVO-ratio-vs-data-size figure proposed in positioning.md as Figure 1. That only
works if C4 is fixed.

## 3. Critical issues

### C1. "Learnability" may just be text length, and there is no baseline to show otherwise

*Objection.* At ~1 MB with 2–3M parameters and 10 epochs (configs/bible.yaml), models are far from
the entropy of the text. Total bits per verse then scale with sequence length, so byte premium
"explains" variance almost mechanically. H3 will likely be supported (the simulation gives
writing ΔR² 0.75 vs ≤0.16 for any grammatical block), and a reviewer will say it shows nothing about
orthography, only that small models charge per symbol. Mielke et al. found that simple text
statistics predict difficulty; the paper has no baseline that would show the neural models capture
anything beyond those statistics.

*Fix.*
1. Add a **non-neural compression baseline** per language, trained on the same training books and
   scored on the same test verses: a KN-smoothed byte or character n-gram model, or PPMd/zstd with a
   training-set dictionary. Report its ranking against the neural ranking (Spearman ρ) and refit
   H1–H3 on neural bits *minus* baseline bits as a registered secondary outcome. If the neural
   ranking is the n-gram ranking, say so. Cheap: CPU minutes per language.
2. Report H3 on the UN arm at 5, 50 and 500 MB (exploratory). If the writing-system share falls as
   data grows, H3 is a small-data artefact; if it holds, it is a finding.
3. Six byte premiums come from the Bible text itself (jav, quy, gug, quc, ipk, aii) and one from
   FLORES (tha); the rest are from NLLB. A predictor computed from the outcome corpus is partly
   circular. Mark them and run H3 without those six languages as a sensitivity check.

*Owners:* analysis pipeline (baseline and refit), pre-registration (register the secondary before
the tag).

### C2. H2 (agglutinative vs fusional) is not identified in this sample

*Objection.* Of the 13 languages coded fusional in `morph_type_prereg`, 12 are Indo-European; the
13th is Dholuo. The agglutinative group (21) has one Indo-European language (Persian, coded with low
confidence). With a family random intercept, the contrast is close to Indo-European vs everything
else, and the family term absorbs most of it. The simulation shows the consequence: 90% CI
[−0.087, 0.212] against bounds of ±0.070. H2 cannot be supported however small the true effect is.
A reviewer will say H2 was registered knowing it would come back inconclusive.

*Fix.*
1. Before the tag, add a **power statement for H2** to the pre-registration (from the existing
   simulator, run on the current sample) and say plainly that a cross-language H2 is expected to
   be inconclusive.
2. Add a **morphology counterfactual** to the causal arm: an information-preserving "fusionalize"
   transform on Turkish (merge case+number, or person+tense, suffix sequences into portmanteau
   forms through a fixed bijective table), against a Turkish identity control. With the existing
   English case-add transform, this gives a causal agglutinative-vs-fusional contrast in both
   directions. Register it under H4 (or as H2b) before training.
3. Add a continuous secondary predictor (e.g. a Grambank-based fusion/exponence index), which uses
   the within-family variation that the binary label throws away.

*Owners:* pre-registration; counterfactual transforms (Turkish fusionalize; needs a pinned Stanza
Turkish model); typology (continuous index).

### C3. H1 rests on a handful of languages once script is adjusted for

*Objection.* SOV and writing system are entangled in the sample. Eight of the nine abugida
languages are SOV. Median byte premium is 1.71 for SOV against 1.18 for SVO. 11 of the 18 SOV
languages are agglutinative. After the writing-system adjustment in PR #30 (correct, and well
motivated by the simulation), the SOV–SVO contrast is identified mostly by about seven
alphabetic-script SOV languages, three of them Turkic. In the simulation, the adjusted 90% CI is
[−0.074, 0.016]: it just misses ±0.070 even with a true effect of zero. A reviewer will ask about
power, and why "supported" would mean more than "we could not detect it".

*Fix.*
1. Rerun the simulator on the **current** 49-language sample. `fake-report.md` still uses the old
   list (kaz, khm, mlt, eus, cym, hye, kat, khk), and the 12% spurious-SOV figure cited in
   PR #30 comes from it. Use a realistic between-language residual SD (e.g. from the spread of
   Mielke et al.'s d_j). Report the probability that H1 is supported when the true effect is 0, and
   record it in the pre-registration before the tag.
2. If that probability is low, say so in the pre-registration and the paper, and move the weight
   of the word-order claim to H1b and the Bible SOV counterfactual. Do not change the SESOI after
   the fact.

*Owners:* analysis pipeline (simulation on the current sample), pre-registration.

### C4. H1b cannot adjudicate Arzt et al. without a positive control and a capacity check

*Objection.* H1b is the paper's headline test, and a null result is what the "data, not grammar"
story needs. A reviewer will argue a null is expected for three reasons unrelated to word order:

1. **Capacity.** The model is fixed at ~10M parameters up to 500 MB. Positioning.md notes that the
   Goldfish gap appears exactly where Goldfish moves from 39M to 125M parameters. A 10M model at
   500 MB is capacity-bound and may be unable to exploit *any* order difference. "Fixed model" also
   means "different regime from Arzt".
2. **Weak manipulation.** Core S/O/V permutation of English (no case, no postpositions, no
   head-final morphology) is not what makes Turkish or Hindi SOV. White & Cotterell (2021, cited)
   already found small word-order preferences in LMs on artificial languages.
3. **No sensitivity check.** Nothing shows the pipeline *can* detect a word-order cost at 500 MB.

*Fix.*
1. **Positive control (sensitivity):** at 5 and 500 MB, also train a deterministic
   "hard" ordering known to cost bits, such as the Kallini et al. (2024) local-shuffle or
   partial-reverse impossible-language transform, against the same identity control. If that
   transform's cost grows with data and SOV's does not, a null on SOV means something. It costs one
   variant × 3 sizes × 3 seeds.
2. **Capacity arm:** at 500 MB, SOV vs identity with a ~40M model (Goldfish-like), 1–3 seeds,
   reported as a registered secondary. If Mac Mini time is short, run 50 MB only.
3. Show the consistent head-final variant (already a registered secondary) beside the SOV result
   in the headline figure, since it is the closer analogue of a natural SOV language.
4. Register all three in PR #30 before any UN run is scored, as PR #30 already requires for H1b.

*Owners:* pre-registration (registration); counterfactual transforms (the impossible-language
variant on UN English); Bible-arm / Mac Mini schedule (compute for the capacity arm).

## 4. Major issues

### M1. "Content-identical" is overclaimed, and translation age is confounded with word order

The translations differ in source text, era and register. Thai is translated from the English KJV;
Greek, Korean, Malagasy and Māori are 19th- or mid-20th-century editions; styles range from literal
to meaning-based. Translation year is unbalanced across the H1 contrast: four SVO editions in the
confirmatory sample date from 1876–1938 (rus, fra, cmn, fin), while the oldest SOV edition is from
1961 (kor). Only translation *style* is a registered control. *Fix:* say "content-parallel" (or "same
source content") rather than "content-identical" in the abstract and introduction; register an
"edition before 1950" sensitivity refit for H1–H3; in Limitations, name the translations made from
English (Thai) and those with archaic orthography. G3 should report which eight languages it uses;
if they are all modern, high-resource editions, G3 understates translation noise. *Owners:*
pre-registration, paper.

### M2. The final checkpoint confuses learnability with how far each language has overfit

All languages run 10 epochs with fixed steps per epoch. Token-hungry languages process more tokens
per step, so they reach their best dev loss at different epochs, and some may be overfitting by the
final checkpoint. Final test bits then partly measure where each language sits on its own
over/underfitting curve. *Fix:* log dev bits at all 20 checkpoints (the dev split from the training
books exists, PR #15) and show that the final checkpoint is within ε of each language's dev minimum.
Register "test bits at the dev-best checkpoint" as a secondary outcome for H1–H3. If many languages
are still improving at epoch 10, or have turned upward, say so before freezing epochs. *Owners:*
hyperparameter pilot (check the curves now), pre-registration.

### M3. The gate will pass for the wrong reasons, so the synthetic arm is effectively dead

G1a (seed stability) and G2 (UN 5 vs 500 MB, n = 6) are dominated by orthographic length, for
example Chinese against Arabic, so both will almost certainly pass (simulation: 0.99 and 1.00)
whatever grammar does. The pre-registration admits this for G1a. A reviewer will ask why a gate that
cannot fail is presented as a design feature. *Fix:* report G1a and G2 also on writing-residualized
rankings (residuals of the H3 writing-block model) as reported, non-gating values. In the paper,
move the synthetic arm to a short "pre-registered contingency, not triggered" paragraph and an
appendix, not a full section of the method.

### M4. The H3 bootstrap understates uncertainty

`family_boot` in `src/scdg/analysis/confirmatory.R` resamples languages *within* each family. Ten of
the 17 natural families have a single language, so those languages never vary across draws, and
the CI is too narrow. *Fix:* use a two-stage cluster bootstrap (resample families, then languages
within families), or a plain language bootstrap, for H3 and for the H1/H2 robustness intervals.
Update the pre-registration wording from "stratified by family" to match. *Owners:* analysis
pipeline / pipeline audit, pre-registration.

### M5. H4 is an existence claim that is nearly guaranteed to come out "supported"

"At least one of about seven transforms converges within 5% and changes normalized AUC" has no
smallest effect for speed. With 5 seeds and verse-level rows, a tiny AUC difference is significant
(simulation: five of seven pass). *Fix:* add a SESOI for speed (e.g. |ΔAUC_norm| ≥ 0.02, or ≥ 5%
of the identity control's AUC) and require the Holm-adjusted CI to exclude it. Register signed
predictions for at least the word-order and case transforms, so the arm tests theory rather than
counting effects. Make the per-transform forest plot of effect sizes the result, not the H4
verdict.

### M6. Only two base languages and unnatural combinations

All causal estimates come from English and Hindi. Transforms produce feature combinations that no
language has (e.g. SOV with prepositions). A reviewer will say the effects are about how far a
variant is from its base language, not about the feature. *Fix:* report the share of sentences each
rule applies to and parser accuracy on a hand-checked sample (already a TBD in appendix C). Add the
Turkish base from C2 so one SOV, agglutinative base exists. Discuss White & Cotterell (2021) and
Kallini et al. (2024) directly as the closest causal results.

### M7. Pre-registration integrity and drift between paper, prereg and code

- `main` contains analysis code that implements prereg PR #30 (writing-adjusted H1/H2, run-level H4,
  H1b), but PR #30 itself is still open, so the registered text on `main` does not match the code.
- The paper on `main` is stale. Paper PR #10 is open. Even PR #10 does not mention H1b or the
  writing-adjusted H1 model.
- A git tag alone is a weak timestamp: tags can be moved, and the repository is already public.

*Fix:* merge PR #30, then refresh paper PR #10 against it and merge, then tag `prereg-v1`. Archive the
tagged commit in Software Heritage (free, third-party timestamp) or as a Zenodo release with a
DOI, and cite it in Appendix D. List in Appendix D every run made before the tag (pilots on
English/Turkish/Mandarin training books), with a statement that no test book was scored.
*Owners:* pre-registration, paper.

### M8. Related work gaps

The draft does not cite several papers a typology reviewer will expect. **Verify each before
citing.**
- Koplenig, Wolfer & Meyer (2023, *Scientific Reports*): learnability across more than 1,000
  languages from parallel text, including the Bible, with PPM and neural models. This is the closest
  large-scale predecessor for RQ1.
- Gerz et al. (2018, EMNLP): typology and LM difficulty across 50 languages.
- Hahn, Jurafsky & Futrell (2020, PNAS) and Futrell, Mahowald & Gibson (2015, PNAS): efficiency
  and dependency-length accounts of word order, which predict *which* counterfactual orders should
  be easier.
- Bentz et al. (2017, *Entropy*): word entropy across more than 1,000 languages on parallel text.

*Owner:* paper.

## 5. Minor issues

- "50 languages from 18 families": 18 includes the constructed language; the confirmatory sample is
  49 languages in 17 Glottolog families, 10 of them singletons. Say this in the abstract and in §3.
- The abstract gives model sizes of 1–10M; Limitations gives 1–30M. Scale checks at 3M and 30M are in
  the results plan but not clearly in the pre-registration.
- Limitations lists Khmer, Odia and Burmese as high-risk. The registered high-risk set is ell, kor,
  jav, plt, mri, zul, gug, and Khmer has left the sample (PR #10 fixes the data section but not the
  `main` copy).
- §4 says eBible "was curated for permissive licenses", but several picks are CC BY-NC-ND and four
  come from bible-corpus with unverified rights (amh, zul, kor, fin). Say which weights can be
  released (see `release/`).
- §5 author note about the 256 vs 1,024 context is resolved (1,024). Remove it.
- Report the test-set size (685 units, epistles only) and that the test genre (epistles) differs from
  much of training (Gospels, Acts, Revelation). This is fine, but a reviewer will ask.
- Bits per English character is used "for display". Also report FLORES BPEC for the UN models, so
  numbers sit directly beside Arzt et al.'s Table 1 (positioning.md already suggests this).
- arXiv 2612.28351 and the PARALLEL-10 source paper are still unread (positioning.md). Read both
  before posting.

## 6. Questions a reviewer will ask (answers belong in the paper)

1. Is the NT large enough? Mielke et al. said it may undertrain. Show dev curves plateauing (M2).
2. What would a 5-gram model rank? (C1)
3. What power did H1 and H2 have? (C2, C3)
4. Why should a null on English-SOV at 10M parameters say anything about natural SOV languages at
   125M? (C4)
5. Could older, formal translations on the SVO side drive the contrast? (M1)
6. Which runs happened before the pre-registration tag, and how can a reader verify the date? (M7)

## 7. Fix routing

| Fix | Owner thread | Must happen before the prereg tag? |
| --- | --- | --- |
| Register compression-baseline secondary (C1), H2 power statement (C2), H1 power (C3), H1b positive control + capacity arm (C4), edition-age refit (M1), dev-best secondary (M2), residualized gate values (M3), bootstrap wording (M4), H4 speed SESOI and signed predictions (M5), Turkish fusionalize transform (C2) | Write the pre-registration | Yes |
| n-gram/PPM baseline and residual refit (C1); simulator on current sample with realistic SD (C3); cluster bootstrap (M4); residualized G1a/G2 (M3); H3 sensitivity without Bible-derived byte premiums (C1) | Build analysis pipeline and figures / Audit the pipeline for bugs | Simulation: yes. Code: before scoring |
| Turkish fusionalize transform; impossible-language positive control on UN English; rule-coverage and parser-accuracy numbers (C2, C4, M6) | Build counterfactual grammar transforms | Yes (registered before training) |
| Continuous fusion index (C2) | Code typology features for 50 languages | Yes |
| Dev curves at 10 epochs: plateau or overfit? (M2) | Tune hyperparameters with pilot runs | Yes (before epochs freeze) |
| Capacity arm compute (40M model at 500 or 50 MB) (C4) | Run the Bible arm on GitHub runners / Run Mac Mini downloads and benchmark | Schedule only |
| Story reframe, "content-parallel" wording, families count, stale text, related work, Appendix D run list and archive (§2, M1, M7, M8, minor) | Draft the NeurIPS paper | Wording: no. Appendix D: at tag |
