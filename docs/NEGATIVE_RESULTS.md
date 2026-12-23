# Negative, null and failed results

This is the register of everything in the study that came out against a hypothesis, failed a check, could not be
decided, broke, or was abandoned. It exists so that nobody has to reconstruct these from pull requests, reviews
and chat logs. Positive results are in the paper; this page is the other half.

**As of:** interim build of 2026-12-22 20:47 UTC from main `87b47c97c4` (535 runs), unless a line names another
source. Numbers marked *(interim)* come from that build, whose arms are mostly incomplete, so they will move.
The live numbers are always in `interim/INTERIM.md` on the
[`progress` branch](https://github.com/pikulsomesh/same-content-different-grammar/blob/progress/interim/INTERIM.md);
when this page and that file disagree, that file wins. Update this page when a verdict changes.

Units: log2 bits per held-out verse (or UN sentence); the registered smallest effect of interest (SESOI) is
±0.070 log2 bits, about 5%.

## The short version

| # | Result | Status | Where |
|---|---|---|---|
| 1 | **G3 failed**: translation share of variance 0.405 against a 0.200 threshold, so the registered plan calls for the 50-language synthetic corpus, and every Bible-arm verdict stays provisional until it replicates. | final (arm complete, 24/24) | §1 |
| 2 | **H1, H2, H3 inconclusive**; H1 and H2 are flagged low-powered by the registered rule. | interim | §1 |
| 3 | **H4 inconclusive**: 0 of 5 confirmatory edits change learning speed, and the speed measure cannot resolve a 2% effect. | interim | §1, §2 |
| 4 | **The Bible parse-noise control costs as much as the word-order edits** (+0.041 against SOV +0.039, head-final +0.043). | interim, 5 seeds | §2 |
| 5 | **Every English reorder costs a small nonzero amount**, including harmonic VSO. "Equivalent within 5%" never means "no cost". | interim | §2 |
| 6 | **H1b, the headline, has no data yet**; the first 500 MB launch ran out of memory. | open | §1, §5 |
| 7 | **The 50-language ranking is mostly translation and corpus**: language explains 2.8% of per-verse variance; a second translation of the same language correlates 0.04–0.23 with the first; OpenSubtitles vs Bible ranking ρ = 0.03. | exploratory | §3 |
| 8 | **A character 5-gram reproduces much of the ranking** and beats the neural models on Chinese, Japanese, Korean and Amharic. | complete arms | §2 |

## 1. Registered tests and gate checks

**G3, translation noise: FAILED.** Share 0.405 against 0.200 (between-translation variance 0.00726,
between-language 0.01067; 8 languages; arm complete). Outcome `G1a_or_G3_fails`: generate the full 50-language
synthetic corpus. Under prereg §2 every Bible-arm verdict is provisional until the synthetic arm agrees
(`src/scdg/analysis/replication.py`; DEVIATIONS 2026-12-22). The value rose as runs landed: 0.226 on two runs
(`working-notes/analysis/prereg-check-2026-12-22.md` in the handoff bundle, see `HANDOFF.md`), 0.40 provisional (`docs/synthetic-g3-plan.md`), 0.405 final.
The brief's alternative (translation-style η² 0.100) is reported, not gating.

**G1a, seed stability: incomplete** *(interim)*. 0.974 against 0.900, but only 23 of 50 languages have three
seeds under both tokenizers. Bytes are the weak side (seed pairs 0.974–0.986, BPE 0.999–1.000); with 5 languages
byte G1a sat exactly at 0.90.

**G2, UN 5 MB vs 500 MB: not testable yet.** No UN 500 MB run has finished (0/6). One seed at 500 MB, so G2
stays provisional even when it runs.

**G1b, tokenizer agreement (reported, not gating): 0.906** *(interim)*; earlier 0.776–0.824. A +20% byte
continuation would move it 0.776 → 0.734 (`docs/exploratory-byte-tail.md`), because byte runs are under-trained (§2).

**H1, SOV vs SVO: inconclusive, low-powered** *(interim)*. +0.092 (6.5%), 90% CI [0.007, 0.176], TOST p 0.665.
Realized residual SD 0.119 against the 0.07 rule. Singular fit, refitted without (1|family). Wild cluster
bootstrap p 0.112. Dropping Eskimo-Aleut moves the result across a bound. The sign flips between secondaries:
+morphology −0.072; bytes −0.095; without uncoded languages −0.006. Several secondaries read **refuted**
(unadjusted +0.106, without high-risk editions +0.116, without pre-1950 editions +0.113, + grapheme inventory
+0.109, byte 5-gram refit +0.102), but "refuted" here means the CI excludes 0 with the point outside ±0.07, not that
the effect is at least 5% (paper/REVIEW4.md R3 M2). Against the registered character 5-gram refit the estimate
shrinks to +0.027, CI [−0.046, 0.101]: most of the natural SOV gap is visible to a 5-gram.

**H1b, verb-final English across UN sizes: not run** (0/48 at 5/50 MB, 0/6 at 500 MB). Supported only if all
three sizes pass. Both 500 MB seed-0 runs died in their first launch (§5).

**H2, agglutinative vs fusional with bytes: inconclusive, low-powered** *(interim; 23 of 50 byte languages)*.
+0.167 (12.3%), 90% CI [−0.007, 0.341]. Wild bootstrap over 6 families p 0.464; dropping Koreanic or Turkic moves
it across a bound. Two robustness fits are degenerate (df 0.9–1.2, CIs about ±1 to ±4). One sensitivity fit
(continuous writing block, no script type) is refuted (+0.245, 95% CI [0.080, 0.409]). The registered secondary
"the gap shrinks under bytes" failed (BPE gap 0.049, change under bytes −0.021). Flexivity slope +0.208, CI
includes 0. With 12 of 13 fusional languages Indo-European, H2 is not identified apart from family (paper/REVIEW.md).

**H2b, Turkish fusionalized: supported, but not zero** *(interim, 21/30)*. BPE +0.015, CI [0.010, 0.020];
bytes +0.042. The flexive secondary is inconclusive (one seed). REVIEW4: the transform is cumulative exponence,
not fusional morphology in the full sense.

**H3, writing beats each grammar block: inconclusive** *(interim)*. D_g syntax 0.046, morphology −0.042,
pragmatics 0.122, all lower bounds below 0; every sensitivity inconclusive; 10 terms with VIF > 5 (word order
11.9, relative-clause order 13.0). Under unregistered normalizations the verdict flips both ways (per word:
refuted; per UTF-8 byte: supported).

**H4, single edits change speed: inconclusive, 0 of 5** *(interim)*. Endpoint costs sov 0.039, vso 0.022,
head_final 0.043, gender_add 0.040, case_pron 0.019 (one seed); all ΔAUC below the 0.019 speed SESOI (some are
significant). Hindi Holm members have no runs, so "refuted" is not reachable yet. Signed prediction 1 ("SOV learns
slower") **not supported**, and its "faster" sign is an artefact of dividing AUC by a higher endpoint. Predictions
2 and 3 not run. Dev-best checkpoint secondaries for H1–H3 and all four coding-sensitivity refits are also inconclusive.

## 2. Controls and checks that went against the story

- **Parse-noise control (Bible, exploratory, PR 153).** Swapping two sibling constituents in about 21% of identity
  verses costs +0.041, 90% CI [0.037, 0.046], 5 seeds, the same size as SOV (+0.039), head-final (+0.043) and
  postpositions (+0.034), and more than VSO (+0.022) or relative clauses first (+0.018). At Bible scale the
  reorder costs cannot be told apart from the cost of any edit. *Earlier paper drafts said the Bible arm had no
  parse-noise control; that was wrong.*
- **Every edit costs something.** Case 0.014, case_pron 0.019, gender 0.040 and every reorder above, each about
  10 seed SDs from zero while inside the ±5% band. Write "equivalent within 5% and different from zero".
- **The per-verse mechanism explains little** (`docs/exploratory-cf-per-verse.md`). Dependency length and parse
  sensitivity explain 2–11% of the reliable per-verse cost; parse-stable verses with no dependency-length change
  still cost +0.018 to +0.031; 30–40% of changed verses get cheaper; postpositions cost +0.015 even on verses they
  did not change.
- **Parser agreement at or below the 70% bar** (`results/counterfactual/ud_parser_check.md`): consistent head-final
  64.8%, sov_case 69.8%, Hindi SVO 63.6%, Hindi VSO 67.6% (demoted to exploratory); xov, the H1b primary, 70.2%;
  sov_case_pron 70.1% (69.5% in the previous run). The binomial SE is about 1.2 pp, and EWT sentences are much
  shorter than UN sentences, so these are optimistic for UN.
- **The H1b verb-final rule centre-embeds clausal complements** with their initial complementizer, which no natural
  OV language does (REVIEW4 R1 C1; `src/scdg/counterfactual/reorder.py`). Registered as an exploratory split.
- **Other transform-validity problems** (REVIEW4 R1 M4): relative pronouns stay clause-initial in relcl_pre and
  consistent head-final; Hindi head-initial is effectively case prefixation; stem allomorphs leak information.
- **The speed measure cannot see speed.** About 87% of the loss drop is before the first checkpoint; normalized AUC
  is 1.02–1.03 per run, so the 2% SESOI is two thirds of the available range (DEVIATIONS 2026-12-22 measurement note).
- **UN 5 MB models overfit before epoch 10** (dev minimum at epochs 7–8; final about 0.8% above it); BPE Bible runs
  reach their dev-best at epoch 12–36 of 40; Mandarin and Haitian end 2–3% above their curve minimum.
- **Byte runs are still improving at the last checkpoint** (dev-best = final in 75% of byte runs; up to 0.92% in
  the last 5% of training). Byte seed spread (median 0.014) is about the gap between neighbouring languages.
- **Neural models lose to a character 5-gram** on Japanese (+0.058), Korean (+0.048), Mandarin (+0.042) and Amharic
  (+0.035) (`docs/exploratory-cjk-gap.md`); neural vs char 5-gram ranking ρ 0.719.
- **Script is not free for BPE**: lossless Latin Arabic +0.021, Latin Uyghur +0.022.
- **The GPT-2 recipe is not efficient**: a Llama-style model is 0.028–0.052 log2 bits better in every language with
  fewer parameters (ranking unchanged, ρ 0.993).
- **Positive control (graded local shuffle) not run yet**, so no UN-scale sensitivity has been shown.

## 3. Exploratory analyses with null or unfavourable findings

- **Scale corpora do not reproduce the Bible ranking**: OpenSubtitles 5 MB vs Bible ρ = 0.03 on six languages
  (−0.70 without Arabic); 6 of 15 pairs reverse; Mandarin goes from 1st to 5th (`docs/exploratory-scale-rankings.md`).
- **A second translation is a different "language"**: per-verse correlation with the first translation 0.04–0.23
  (BPE); in 4 of 5 languages, 6–14 other languages are closer to the main translation than its own second
  translation (`docs/exploratory-translation-fingerprint.md`).
- **Translation choice is as large as language**: swapping translations moves a language by 0.01–0.35 log2 (4 of 8
  at or above the SESOI; Indonesian −0.354, rank 50 → 39); meaning-based vs formal style differs by about 0.07.
  Odia, Indonesian and Persian ranks are explained by translation style (`docs/exploratory-rankings.md`,
  `docs/exploratory-script-translation.md`).
- **Language explains 2.8% of per-verse variance** (verse 86.0%, interaction 11.2%), and the char 5-gram shows the
  same split (`docs/exploratory-content-share.md`).
- **Other normalizations scramble the ranking**: Spearman with the registered ranking per character 0.215, per word
  0.424, per UTF-8 byte −0.206 (BPE).
- **Naturalness adjustment** (Goldfish) shrinks H1 to +0.021; without Bible-exposed languages H1 is −0.097 and H2 is
  unestimable (df 0.8). No Goldfish model for quc, ipk, aii.
- **Verse difficulty is only partly shared**: mean pairwise ρ 0.395; 22 verses hard everywhere; proper-noun density
  has no effect (p 0.267).
- **Byte rankings settle late** (ρ 0.63 at epoch 2). This analysis is in PR 166, which is not merged.
- **Persian cannot enter G3**: its only open second text misses 5 units.

## 4. Design flaws found in review, and what was done

| Flaw | Fix |
|---|---|
| Dec 20 pilot scored the test books before the freeze (Mandarin byte, 278 bits/verse) | Disclosed (DEVIATIONS 2026-12-21); trainer refuses the test split before the tag (PRs 83, 89) |
| Dec 22 post-tag analysis changes (Holm family of 7, H1b needs all 3 sizes, failed-run and singular-fit rules) were made after interim values were seen | In DEVIATIONS; REVIEW4 R3 C1 asks that the paper say so explicitly |
| G3 formula counted translation variance as language variance (a true 0.20 read as 0.17) | Fixed, PR 74 |
| CI never ran the R models; failed-run rule not applied | Fixed, PR 74 |
| Unadjusted H1 gave "SOV +12%, refuted" on fake data with no effect (SOV languages mostly use abugidas) | Writing-system block added, PRs 25, 30 |
| H4 CIs about 10× too narrow (no run-level effect) | (1\|variant:seed), PR 25 |
| H3 bootstrap of a maximum is inconsistent | Intersection–union test |
| H1b first used S-O-V-X, a rare type | Primary is verb-final X-O-V; still OV with prepositions, rare in WALS |
| 10 epochs at 500 MB infeasible; data and repetition change together along the scale axis | 2 epochs at 500 MB (PR 111); disclosed |
| H1b cannot test a model-size account with a fixed 10M model | 40M capacity arm, compute-permitting, 0/2 runs |
| Positive control too strong to validate 5% | Graded doses p10/p25/p100 |
| Missing typology coded as a feature value (politeness missing for 16 languages, evidentiality 20) | Sensitivity without uncoded languages; disclosed |
| Variety mismatches (quh filed as quy, gui as gug, Caribbean Javanese with Javanese values) | Open (REVIEW4 R1 M3) |
| Lossy or non-injective transforms (Hindi gender removal, Hindi romanization, tur-cf-flexive, head-only case) | Demoted to exploratory or made lossless (PR 104 and DEVIATIONS 2026-12-20/21) |
| Relinearization moved untargeted words (non-projective subtrees) | Fixed, PR 64 |
| About 60 paper claims did not match the code (byte parameters, weights claim, Gerz "parallel") | paper/AUDIT.md, applied in PR 171 |

## 5. Engineering failures, reruns and dead ends

- **PR 15**, before any results: tokens past the context scored 0 bits; a stray `\r` shifted UN/OpenSubtitles rows
  between languages; document ids leaked between train and test; test text leaked into some training data.
- **PR 64**: the byte trainer silently truncated long verses (43 of 50 languages had units over 1,024 bytes); byte
  context raised to 6,144.
- **PR 88**: MLX AdamW had no bias correction, so MLX runs before it used a different recipe. Reported runs use torch.
  MLX also lost the Mac Mini benchmark and was dropped.
- **PR 125**: the renderer glued moved words to punctuation (up to 33 per 100 sentences for local shuffle); variants
  rebuilt and retrained; PR 128 added data hash checks.
- **PR 130**: an xov reorder produced a training sentence identical to a test sentence; colliding rows are dropped.
- **PR 152**: the first UN 500 MB launch ran out of memory encoding 2.66M lines; both runs died and restarted with
  chunked encoding and automatic chaining (about 34 h per run).
- **PRs 146, 148, 156**: analysis crashes (Tok Pisin vocabulary, a constant covariate) left interim builds without
  H1–H4 output.
- **PRs 131, 135**: interim pages went stale because bot merges do not trigger workflows and cron rarely fired.
- **PRs 111, 109**: no config encoded the 2-epoch 500 MB budget; the Bible no-truncation guard blocked the scale
  recipe check.
- Torch 2.16 cannot load Stanza checkpoints; parsing pins torch 2.9.1.
- **Synthetic corpus**: Wikidata throttled name lookups (Amharic 1 name, Azerbaijani 0), so names became
  model-chosen (PR 205); only about 58% of seeds produce a valid spec within 10 tries, so seeds went from 1,500 to
  4,500 (PR 207); a cell interrupt killed vLLM (PR 206); the paid bake-off judge was skipped; NVIDIA's free tier
  cannot be used for a released corpus (its terms forbid distributing outputs); the Mac Mini generation route was
  dropped for Colab.
- Cloud sessions cannot reach query.wikidata.org, Hugging Face or GitHub artifact storage; GitHub deletes the weight
  artifacts 90 days after each run (first on 2027-03-21).

## 6. Data limitations

- **8 planned languages have no openly licensed Bible** (Welsh, Kazakh, Mongolian, Georgian, Khmer, Maltese, Basque,
  Armenian), replaced by K'iche', Esperanto, Tok Pisin, Dholuo, Iñupiaq, Igbo, Assyrian Neo-Aramaic and Azerbaijani,
  losing the Kartvelian, Mongolic and Basque families (`data/bible/README.md`).
- **Zulu source duplicates chapters** (EPH 2 as EPH 3, ROM 11 as ROM 12): 30 units dropped everywhere; the Zulu
  edition is unidentified.
- **High-risk editions**: Greek 1850, Korean 1961, 19th-century Malagasy and Māori, Suriname Javanese, Bolivian
  Guarani; Thai is translated from the KJV; two second translations derive from the same English source as the
  English pick.
- **Licensing**: 13 texts allow metrics only (ND/NC), 4 still to verify (fin, kor, amh, zul); OpenSubtitles has no
  licence (metrics only); UN and OpenSubtitles manifests not committed.
- **Typology coverage is uneven**: 7 languages have none of the 28 WALS features, 8 have no Grambank entry;
  Indo-European is 16 of 50 by Glottolog, over the cap of 15; byte-premium sources disagree by over 15% for three
  languages (`typology/docs/discrepancies.md`, written before Assyrian Neo-Aramaic replaced Central Kurdish).

## 7. Open, and could still turn negative

1. H1b has no data; if the positive control shows no sensitivity, a level H1b result says nothing.
2. If the synthetic arm disagrees with the Bible arm, the Bible verdicts become "arms disagree (not supported)".
3. If the UN parse-noise control matches the verb-final cost, H1b is uninterpretable, as the Bible reorders now are.
4. G2 untested; G1a incomplete for bytes; H2 rests on 23 of 50 byte languages; Hindi counterfactuals have 0 runs;
   case_pron and Turkish flexive have one seed each; the 40M capacity arm has 0 runs.
5. H1's sign depends on the morphology adjustment (11 of 18 SOV languages are agglutinative).
