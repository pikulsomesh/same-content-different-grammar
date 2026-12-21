# Positioning against the closest competitors

Literature check of Dec 21, 2026. Numbers below were read from the papers themselves (ACL
Anthology / arXiv / alphaXiv copies); section and table references are given where the paper has
them. Related-work text in `sections/02_related_work.tex` and the introduction now uses these
numbers.

## Bottom line

1. **Nobody has done this study yet.** No paper found trains monolingual models on
   content-identical text across a typologically balanced sample of ~50 languages, tests typology
   with pre-registered equivalence tests, and adds single-feature counterfactuals of natural text.
   The closest pieces each do one part (table below).
2. **The brief's "sharpest headline test" cannot be run with the current arms.** Arzt et al. find
   *no* SVO–SOV difference at 5 MB; the gap appears only at 100 MB and 1 GB. Our Bible arm is about
   1 MB per language (NT only), so a Bible null on H1 is exactly what Arzt et al. predict and says
   nothing about their SVO advantage. The UN six (ar, zh, en, fr, ru, es) contain **no SOV language**,
   and the OpenSubtitles add-on has two (Turkish, Persian) with looser content matching. As designed,
   no arm measures an SOV–SVO gap on content-identical data at ≥100 MB.
3. **Fix (recommended):** a *scale counterfactual*. Relinearize the English UN slices to SOV with
   the existing clause-reorder transform (identity control alongside), and train the same ~10M model
   at 5, 50 and 500 MB. If the SOV penalty stays under 5% while data grows 100×, the SVO advantage in
   Arzt et al. is a data artefact; if it grows the way theirs does (0% → 6% → 10%), word order itself
   costs something at scale. Either outcome is a headline. Cost: parsing ~500 MB of English; if the
   parser is too slow on the Mac Mini, 5 and 50 MB already cover Arzt's 5→100 MB transition. This
   needs a pre-registration amendment before any UN run is scored (owner: pre-registration thread).
4. **Reframe the contribution against Arzt et al., not against Mielke et al.** Arzt et al. already
   *believe* the SVO advantage is data-driven; they could not show it (resourcedness explains only
   ~20% of the growth). Our pitch is "we supply the controlled test they could only proxy", which
   is stronger and less adversarial than "we overturn the SVO advantage".

## What each competitor did, in numbers we can compare to

### Arzt, Hanbury & Blevins (EMNLP 2026; arXiv 2608.15129) — the closest competitor

Now published at EMNLP 2026 (Budapest, pp. 56198–56219); `references.bib` updated.

- **Natural-language setup.** They did not train new models: they scored existing **Goldfish**
  models on FLORES-200 (parallel evaluation, not parallel training). 68 languages available at all
  four sizes (some figures say N=62). Metric: **bits per English character (BPEC)** = corpus NLL /
  English character count (Eq. 1, after Cotterell et al. 2018). On a fixed evaluation set this ranks
  languages identically to our bits per verse.
- **Table 1 (median BPEC, IQR):**

  | Order (n) | 5 MB | 10 MB | 100 MB | 1 GB |
  |---|---|---|---|---|
  | SVO (32) | 2.13 | 2.00 | 1.55 | 1.32 |
  | SOV (22) | 2.13 | 2.02 | 1.64 | 1.45 |
  | VSO (3) | 2.20 | 2.06 | 1.64 | 1.42 |
  | No dominant (11) | 2.13 | 2.00 | 1.56 | 1.33 |
  | SOV/SVO ratio | **1.00** | **1.01** | **1.06** | **1.10** |
  | Cliff's δ | 0.00 | −0.10 | −0.60*** | −0.76*** |

  Mann–Whitney p = .99 at 5 MB, p < 1e-5 at 1 GB. PUD-subset check (13 SVO, 4 SOV): 2.20/2.16 at 5 MB,
  1.38/1.49 at 1 GB.
- **Controls (mixed-effects).** is_SOV × size β = +0.049 (p < .001), +0.038 (p = .001) with
  morphology, script and data-composition covariates. Resource level explains ~20% of the growth
  (M7: resource × size β = −0.012, p = .037). SVO languages are more resourced (mean class 3.35 vs
  2.24). Script is entangled: 71% of SOV vs 19% of SVO languages are non-alphabetic.
- **Two confounds they do not discuss that we should point out (carefully):**
  - **Model size steps with data size.** Goldfish uses a 39M-parameter model at 5 and 10 MB and a
    125M GPT-2 at 100 MB and 1 GB. The SVO–SOV gap appears exactly at that step. Our design keeps
    the model fixed across scales, so it separates the two.
  - **Training data is size-matched, not content-matched.** Goldfish sizes are byte-premium-scaled,
    but sources (Glot500, MADLAD-400, Chang et al. 2024a) differ in domain and cleanliness, as the
    Goldfish paper itself states.
- **Artificial languages.** 192 PCFG languages; left-branching relative clauses easier (paired
  d_z = +2.74 at 5 MB, +3.52 at 10 MB; ΔPPL 4–7). 20.6M-parameter, 4-layer GPT-2, 15k BPE. Not a
  threat: fully artificial vocabulary; our counterfactuals edit natural text.
- **Their future work** (larger models, spoken data, fine-tuning, interpretability, per-language
  annotation of source/register/cleanliness) does **not** include content-parallel training. Low
  risk that they scoop the Bible/UN design, but they are the obvious reviewers.

### Mielke et al. (ACL 2019)

- 106 Bibles in 62 languages (+21 Europarl languages; 69 in total), 25,996 shared verses (ILP
  selection, whole Bible, ~700k tokens per Bible). Character and BPE LSTMs (0.4·|V| merges).
- Metric: verse surprisal in bits; paired mixed-effects model gives a per-language difficulty d_j.
  **This is our metric and model.**
- Predictors: vocabulary size strongest for BPE (Pearson r = .742, Spearman ρ = .751); character
  length for char models (r = .527); **WALS 81A word order and 26A affixation: no significant
  differences**; MCC not significant; dependency length r ≈ .5 but not after BH correction.
  Translationese not easier after balancing (−0.0044 ± 0.022).
- Hardest: German, Hungarian. Easiest: English, Lithuanian.
- Their own caveat: **the New Testament alone is too small** and may undertrain. We use NT only —
  answer this directly with learning curves (convergence before the final checkpoint) and the UN
  arm. Do not let a reviewer raise it first.

### Park et al. (TACL 2021) — was missing from the bib; added

- 145 Bibles, 92 languages, 22 families; LSTMs; verse surprisal. Six WALS morphology features
  significant for BPE models (η² ≈ .20–.28); types ρ = .80. Character models: no WALS effect.
  Morfessor/FST segmentation shrinks the effect.
- **Directly contradicts Mielke et al. on morphology with the same kind of data.** Our H2 plus the
  byte vs BPE secondary test can adjudicate: a gap under BPE that vanishes under bytes reconciles
  both (Park's effect is a segmentation effect; Mielke's null is the character-level view).

### Arnett & Bergen (COLING 2025)

- 22 languages (MorphScore), monolingual models from Chang et al. 2023 (4.6M–29.5M params) and
  Goldfish. MorphScore and compression do not explain the gap.
- With byte-premium-scaled Goldfish data: agglutinative **143.62** vs fusional **132.63** mean
  perplexity (~8%), t(137.36) = 1.180, reported p = .077 ("not significant"). The reported p does
  not match the t statistic (two-sided p would be ~.24); either way it is a failure to reject, not
  equivalence.
- **Our angle:** H2 is a TOST with a 5% margin. Their residual 8% gap is *larger* than our margin;
  we can say whether it is real once content, not just size, is matched.

### Goldfish (Chang, Arnett, Tu & Bergen, LREC 2026)

- 1,154 models, 350 languages, 5/10/100/1000 MB byte-premium-scaled; 39M model at 5–10 MB, 125M at
  ≥100 MB; 50k unigram SentencePiece; 10 epochs (more overfit at 5 MB); 512-token sequences;
  evaluated on FLORES-200.
- Own limitation: "corpora for different languages vary significantly both in cleanliness and
  domain coverage"; models "not perfectly comparable across languages".
- **Contamination risk:** Bible-derived text is in their source corpora (they drop languages whose
  *only* data is Bible). Scoring Goldfish on our Bible test verses (prereg §H2 exploratory) and the
  naturalness covariate both need the per-language Bible-source flag that `resolve_goldfish.py`
  already records. For a clean baseline comparison, score Goldfish on FLORES instead.

## Newer work found (2025 – Dec 2026) and threat level

| Work | What it does | Threat |
|---|---|---|
| Yang, Wilcox & Arnett, *Apples to Apples?* (EMNLP 2026) | 50 GPT-2-small models trained on a **content-parallel 10-language corpus** (PARALLEL-10, ~20M words/lang, OPUS sources incl. Bible); shows BPC/BPB/perplexity track orthography (\|ρ\| .81–.94) while sentence NLL does not | **Medium.** Content-parallel monolingual training exists now, but for metric validation on 10 mostly European languages, no typology tests. **Supports our metric** (sentence NLL = bits per verse). Must cite. |
| "Yang et al. (2026)" — source of PARALLEL-10 | Cited by the paper above; not located | **Unknown — check.** If it compares learnability across these 10 languages, it is the nearest scoop on RQ1. |
| Yang, Aoyama, Yao & Wilcox, *Anything Goes?* (ACL 2025) | GPT-2 small on 12 languages with parallel ~10M-word training sets; impossible-language perturbations; Chinese easiest, Arabic hardest; tokens/word vs perplexity ρ = .564 (n.s.) | **Low–medium.** Content-matched cross-language comparison, but 12 languages / 4 families, no typology inference. Cite as prior content-matched comparison. |
| Deng & Steinert-Threlkeld (arXiv 2610.22468, 2026) + Deng MS thesis (UW 2026) | 96 synthetic languages generated from shared MRS semantics (Grammar Matrix), GPT-2 small ×3 seeds, minimal-pair evaluation | **Low for Phase 1, relevant to the synthetic arm.** Same "shared language-neutral content" idea, but fully synthetic grammars, English-derived semantics, minimal pairs not learning curves. |
| Shani et al., *Roots of Performance Disparity* (arXiv 2601.07220) | Survey: cross-lingual gaps mostly reflect design choices, not intrinsic difficulty | **None; useful framing.** Our study is the direct test of their thesis. Author order to re-verify. |
| Hirak, Jumelet & Bisazza (EACL 2026) | Head-finality predicts lower chrF++ in NLLB-200 and Tower+ (β = −2.58, −3.14) | **None.** Downstream SOV penalty in pretrained models; consistent with the data story. |
| Mayer Martins et al. (ACL 2026) | Already cited | — |
| arXiv 2612.28351, *From Linguistic Information Density to Pretraining Efficiency: Evidence from Chinese–English Parallel Texts* (Dec 2026) | Not readable (fetch rate limit) | **Unknown — read before posting.** Two languages only, so low risk to the 50-language design. |

## Proposed story and headline comparison

**One-sentence story:** *When every language learns from the same content, does grammar still
make some languages harder for small LMs — and does the SVO advantage reported on web data
survive?*

**Headline figure (proposed):** SOV/SVO surprisal ratio (y) against training data per language
(x, log scale). Plot Arzt et al.'s four points (1.00, 1.01, 1.06, 1.10) as the web-data reference;
overlay (a) the Bible cross-language contrast at ~1 MB, (b) the English SOV counterfactual at
~1 MB (Bible) and 5/50/500 MB (UN), and (c) the OpenSubtitles tr/fa vs SVO contrast. Shade the
±5% SESOI band. This puts our result and theirs on one axis.

**Headline comparisons, in order:**

1. *Scale counterfactual vs Arzt Table 1* (needs the design addition above): same content, same
   model, 5→500 MB, SOV penalty inside or outside ±5%.
2. *Bible H1/H2 vs Mielke 2019 and Park 2021:* the first transformer re-run of the parallel-Bible
   design with equivalence tests; adjudicate the morphology disagreement with the byte vs BPE contrast.
3. *H2 vs Arnett & Bergen's 8% residual gap:* equivalence at 5% or not, with content matched.
4. *Fixed model size vs Goldfish's 39M→125M step:* report whether any scale trend appears with the
   model held fixed.

**Also report Arzt's metric.** Score UN/OpenSubtitles models on FLORES-200 in BPEC so a reader can
put our numbers next to their Table 1 without conversion (FLORES+ is already in the eval sets).

## Changes made in this PR

- `references.bib`: Arzt et al. → EMNLP 2026; added Park et al. 2021, Yang et al. 2025, Yang,
  Wilcox & Arnett 2026, Deng & Steinert-Threlkeld 2026, Shani et al. 2026, Hirak et al. 2026.
- `sections/02_related_work.tex`: exact numbers for Mielke, Park, Arnett & Bergen and Arzt
  (including the model-size step and script imbalance); new content-matched prior work; a
  paragraph on comparable metrics.
- `sections/01_introduction.tex`: Mielke sample corrected to 62 Bible languages; Park et al. added;
  Arzt paragraph says they scored (not trained) Goldfish and that their controls left ~80% of the
  growth unexplained.

## Open items for other threads

- **Pre-registration:** decide on the scale counterfactual (English UN, SOV vs identity, 5/50/500
  MB, fixed model) before any UN run is scored. Until then the Arzt comparison is exploratory.
- **Paper:** once results exist, choose between the "data, not grammar" and "grammar matters at
  scale" framings of the headline figure; the introduction's last paragraph should state it.
