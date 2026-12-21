# Analysis report

Results `build/interim/results_included` · language table `built from typology/data/features_coded.csv + data/bible/selection.csv` · 282 runs · arms: bible (29 languages), bible-ngram (52 languages, 28 counterfactual variants, 8 extra translations), bible-ngram-char (52 languages, 28 counterfactual variants, 8 extra translations), os-5mb (2 languages)

Primary outcome: log2 of the total bits needed to encode each held-out verse at the final checkpoint (prereg section 4). A ranking orders languages by mean log2 bits per verse. Learning speed is the area under the mean-surprisal curve over the 20 checkpoints divided by the final surprisal.

## Decision gate (prereg section 6)

| check | question | value | threshold | passed | status |
|---|---|---|---|---|---|
| G1a | Bible rankings stable across seeds | 0.900 | 0.900 | n/a | incomplete: 5 of 50 registered languages with 3 seeds under both tokenizers |
| G1b | Rankings agree across tokenizers (reported, not a gate) | 0.943 | — | n/a | ok |
| G2 | UN rankings at 5 MB match rankings at 500 MB | — | 0.800 | n/a | incomplete: no un-5mb / un-500mb runs |
| G3 | Translation noise is small relative to language differences | — | 0.200 | n/a | incomplete: no extra-translation runs in bible-xt/ |


G1a seed pairs: bpe: seed 0 vs 1 0.997; bpe: seed 0 vs 2 1.000; bpe: seed 1 vs 2 0.997; byte: seed 0 vs 1 0.900; byte: seed 0 vs 2 1.000; byte: seed 1 vs 2 0.900

G3 (brief's version, reported): translation-style eta squared 0.220.

**Outcome:** `incomplete`. The gate cannot be decided until every check has its inputs.

Writing-residualized gate values (reported, not gating; rankings replaced by residuals of the writing-system model): G1a 0.991 (log byte premium + script type + space separation); G2 n/a (no UN runs).

Neural vs n-gram compression baseline rankings (Spearman rho): bpe vs bible-ngram-char 0.799 (29 languages); byte vs bible-ngram-char 0.829 (6 languages); bpe vs bible-ngram 0.640 (29 languages); byte vs bible-ngram 0.829 (6 languages).

## Registered hypothesis tests (R, lme4 + lmerTest)

**Not run:** failed. 

```
Error in fit_lmm_chain(fixed, re, data, REML) : 
  no fallback step could fit y ~ word_order3 + log_bp + script_type + space_separated + translation_style
Calls: h1_test -> fit_lmm -> fit_lmm_chain
Execution halted

```


## Coding notes

- Left out of the confirmatory H1–H3 models (prereg section 2): epo.
- Byte premium source: published (Arnett et al. 2024).
- Morphological type source: typology codebook (features_coded.csv: morph_type_prereg).
- High-risk editions (robustness check 4): ell, kor, jav, plt, mri, zul, gug.
- `pro_drop` not coded for 4 languages (arb, jav, tgl, urd); they get the level `not coded`.
- `alignment` not coded for 5 languages (amh, arb, som, tel, uig); they get the level `not coded`.
- `adposition_order` not coded for 14 languages (aii, azj, ben, epo, hat, ipk, jav, mal, ory, quc, quy, tgl, tpi, uig); they get the level `not coded`.
- `relclause_order` not coded for 12 languages (aii, arb, azj, ben, epo, gug, hat, ipk, jav, quc, quy, tpi); they get the level `not coded`.
- `politeness_pronouns` not coded for 16 languages (aii, amh, arb, azj, ben, epo, hat, ipk, jav, luo, ory, quc, quy, tel, tpi, uig); they get the level `not coded`.
- `evidentiality` not coded for 20 languages (aii, amh, arb, azj, ben, epo, hat, ipk, jav, luo, mal, ory, pol, por, quc, quy, som, tel, tpi, uig); they get the level `not coded`.

## Rankings (bible, mean log2 bits per verse; seed-bootstrap 95% rank interval) — exploratory

| lang | rank (bpe) | rank (byte) |
|---|---|---|
| kor | 1 [1–1] | nan [nan–nan] |
| ory | 2 [2–2] | nan [nan–nan] |
| cmn | 3 [3–4] | nan [nan–nan] |
| spa | 4 [3–4] | 1 [1–1] |
| tur | 5 [5–5] | nan [nan–nan] |
| fra | 6 [6–6] | 2 [2–3] |
| vie | 7 [7–7] | nan [nan–nan] |
| ell | 8 [8–9] | nan [nan–nan] |
| azj | 9 [8–9] | nan [nan–nan] |
| rus | 10 [10–10] | nan [nan–nan] |
| eng | 11 [11–11] | 4 [4–4] |
| urd | 12 [12–13] | nan [nan–nan] |
| por | 13 [12–13] | 3 [2–3] |
| hin | 14 [14–14] | nan [nan–nan] |
| jpn | 15 [15–16] | nan [nan–nan] |
| deu | 16 [15–16] | 5 [5–5] |
| hun | 17 [17–17] | nan [nan–nan] |
| tel | 18 [18–18] | nan [nan–nan] |
| ben | 19 [19–19] | nan [nan–nan] |
| fin | 20 [20–21] | nan [nan–nan] |
| jav | 21 [20–21] | nan [nan–nan] |
| pol | 22 [22–23] | 6 [6–6] |
| tha | 23 [22–23] | nan [nan–nan] |
| mal | 24 [24–24] | nan [nan–nan] |
| tam | 25 [25–25] | nan [nan–nan] |
| ind | 26 [26–26] | nan [nan–nan] |
| uig | 27 [27–27] | nan [nan–nan] |
| pes | 28 [28–28] | nan [nan–nan] |
| mya | 29 [29–29] | nan [nan–nan] |


## Which verses are hard everywhere? — exploratory, not registered

bible, tokenizer bpe, 29 languages x 673 shared test verses. Per-content difficulty S = log2 bits centred within language, minus the within-language fit on content length (cross-language mean of centred log2 bytes). Proper-noun density: from /home/runner/work/same-content-different-grammar/same-content-different-grammar/data/bible/verse_meta.csv (673 verses matched). Definitions and thresholds: `src/scdg/analysis/verses.py`; content types: `data/bible/verse_sections.csv` (provisional).

- Cross-language agreement of S: mean pairwise Spearman rho 0.437 (median 0.454, min 0.195); within family 0.468, between families 0.428. Total difficulty D (length included): 0.868.
- Split-half reliability of verse means across languages (Spearman-Brown) 0.950; seed noise ceiling within a language 0.972; share of S variance that is shared across languages 0.506. verse means, bpe vs byte rho 0.841.
- **27 verses hard everywhere** (top quintile of S in >= 75% of languages); **89 hard in some** (top quintile in >= 20% and bottom half in >= 25%); 167 verse-language pairs more than 3 robust SDs harder than the verse's cross-language mean.

Hardest verses everywhere:

| verse_id | content_type | mean_S | share_langs_top_quintile |
|---|---|---|---|
| JAS 3:11 | exhortation | 0.780 | 0.931 |
| 1PE 3:3 | exhortation | 0.691 | 0.931 |
| PHP 4:2 | exhortation | 0.611 | 1.000 |
| GAL 4:10 | argument | 0.588 | 0.828 |
| EPH 5:4 | exhortation | 0.567 | 0.862 |
| 1PE 1:24 | exhortation | 0.549 | 0.862 |
| JAS 3:4 | exhortation | 0.548 | 0.793 |
| JAS 3:8 | exhortation | 0.534 | 0.862 |
| 1TH 5:19 | exhortation | 0.523 | 0.759 |
| 1PE 5:8 | exhortation | 0.521 | 0.862 |
| GAL 4:24-25 | argument | 0.518 | 0.862 |
| JAS 5:2 | exhortation | 0.517 | 0.759 |
| JAS 3:5 | exhortation | 0.514 | 0.862 |
| JAS 3:7 | exhortation | 0.510 | 0.828 |
| JAS 4:9 | exhortation | 0.500 | 0.862 |


Most language-specific hard verses:

| verse_id | content_type | mean_S | sd_S_across_langs | share_langs_top_quintile |
|---|---|---|---|---|
| GAL 4:29 | argument | 0.002 | 0.481 | 0.207 |
| PHP 3:14 | argument | 0.240 | 0.445 | 0.448 |
| PHP 4:13 | narrative | 0.030 | 0.444 | 0.207 |
| EPH 5:13 | exhortation | -0.020 | 0.425 | 0.241 |
| GAL 4:11 | argument | -0.016 | 0.393 | 0.207 |
| PHP 2:4 | exhortation | 0.031 | 0.389 | 0.241 |
| GAL 6:15 | exhortation | -0.006 | 0.387 | 0.241 |
| COL 2:9 | argument | 0.188 | 0.386 | 0.448 |
| EPH 6:12 | exhortation | 0.189 | 0.385 | 0.379 |
| COL 2:17 | argument | 0.095 | 0.377 | 0.310 |


Languages with the most language-specific hard verses:

| lang | family | n_language_specific_hard |
|---|---|---|
| pes | Indo-European | 21 |
| ind | Austronesian | 21 |
| jav | Austronesian | 20 |
| mya | Sino-Tibetan | 17 |
| vie | Austroasiatic | 16 |
| pol | Indo-European | 13 |
| tel | Dravidian | 7 |
| eng | Indo-European | 6 |
| uig | Turkic | 5 |
| urd | Indo-European | 5 |


By content type:

| content_type | n | mean_S | mean_D | sd_S_across_langs | share_hard_everywhere |
|---|---|---|---|---|---|
| argument | 212 | -0.037 | 0.135 | 0.252 | 0.014 |
| exhortation | 324 | 0.069 | -0.042 | 0.256 | 0.065 |
| names_lists | 46 | -0.234 | -0.294 | 0.282 | 0.022 |
| narrative | 91 | -0.041 | -0.015 | 0.256 | 0.022 |


Verse-level OLS (HC3 SEs; continuous predictors per 1 SD; content type vs `argument`). Outcomes: mean_S per-content difficulty, sd_S_across_langs language-specificity:

| outcome | term | coef | ci_lo | ci_hi | p | n | r2 |
|---|---|---|---|---|---|---|---|
| mean_S | const | -0.045 | -0.075 | -0.016 | 0.003 | 673 | 0.133 |
| mean_S | log2_length | 0.041 | 0.014 | 0.067 | 0.003 | 673 | 0.133 |
| mean_S | proper_noun_density | 0.011 | -0.011 | 0.034 | 0.335 | 673 | 0.133 |
| mean_S | translation_freedom | 0.060 | 0.036 | 0.083 | 0.000 | 673 | 0.133 |
| mean_S | content_type=exhortation | 0.119 | 0.080 | 0.158 | 0.000 | 673 | 0.133 |
| mean_S | content_type=narrative | 0.004 | -0.047 | 0.055 | 0.880 | 673 | 0.133 |
| mean_S | content_type=names_lists | -0.186 | -0.336 | -0.035 | 0.015 | 673 | 0.133 |
| sd_S_across_langs | const | 0.257 | 0.251 | 0.263 | 0.000 | 673 | 0.526 |
| sd_S_across_langs | log2_length | -0.016 | -0.022 | -0.011 | 0.000 | 673 | 0.526 |
| sd_S_across_langs | proper_noun_density | -0.001 | -0.005 | 0.003 | 0.546 | 673 | 0.526 |
| sd_S_across_langs | translation_freedom | 0.038 | 0.033 | 0.043 | 0.000 | 673 | 0.526 |
| sd_S_across_langs | content_type=exhortation | -0.007 | -0.015 | 0.001 | 0.082 | 673 | 0.526 |
| sd_S_across_langs | content_type=narrative | 0.006 | -0.004 | 0.016 | 0.232 | 673 | 0.526 |
| sd_S_across_langs | content_type=names_lists | 0.028 | -0.001 | 0.058 | 0.058 | 673 | 0.526 |


## Figures (exploratory displays)

![figures/fig1_learning_curves.png](figures/fig1_learning_curves.png)

![figures/fig2_rankings.png](figures/fig2_rankings.png)

![figures/fig3_tokenizer_agreement.png](figures/fig3_tokenizer_agreement.png)

![figures/fig6_ngram_baseline.png](figures/fig6_ngram_baseline.png)

![figures/fig7_verse_difficulty.png](figures/fig7_verse_difficulty.png)


_Built in 287.3 s._


## Other cost normalizations — exploratory (not registered)

The registered outcome is log2 bits per held-out verse. Here each verse's bits are divided by its length in characters (code points), whitespace words or UTF-8 bytes before taking log2 and averaging over verses; the same languages, seeds, verses and models are used. Rank agreement is Spearman rho of seed-mean values against the registered per-verse ranking (95% interval: language bootstrap); Esperanto is left out as in H1–H3. Per word leaves out languages written without spaces (cmn, jpn, mya, tha).

Unit counts: covariates.csv (NT means) (29 languages).

**Agreement with the registered ranking**

| arm | tokenizer | normalization | n_langs | spearman_rho | rho_lo | rho_hi | kendall_tau | max_rank_shift | top_movers |
|---|---|---|---|---|---|---|---|---|---|
| bible | bpe | per character | 29 | -0.184 | -0.558 | 0.227 | -0.123 | 26.000 | cmn 3→29, kor 1→27, ind 26→1 |
| bible | bpe | per whitespace word | 25 | 0.175 | -0.239 | 0.559 | 0.127 | 19.000 | kor 1→20, ind 23→5, tur 4→22 |
| bible | bpe | per UTF-8 byte | 29 | -0.364 | -0.667 | 0.028 | -0.261 | 26.000 | cmn 3→29, mya 29→4, tam 25→1 |
| bible | byte | per character | 6 | 0.314 | -1.000 | 1.000 | 0.200 | 3.000 | deu 5→2, spa 1→4, por 3→5 |
| bible | byte | per whitespace word | 6 | 0.600 | -0.800 | 1.000 | 0.467 | 3.000 | spa 1→4, eng 4→2, fra 2→1 |
| bible | byte | per UTF-8 byte | 6 | 0.486 | -0.800 | 1.000 | 0.333 | 3.000 | deu 5→2, por 3→5, spa 1→3 |


Between the alternative normalizations (Spearman rho): bpe: per character vs per whitespace word 0.338; bpe: per character vs per UTF-8 byte 0.364; bpe: per whitespace word vs per UTF-8 byte -0.165; byte: per character vs per whitespace word 0.600; byte: per character vs per UTF-8 byte 0.943; byte: per whitespace word vs per UTF-8 byte 0.486.


**Primary H1–H3 models refit on each normalization** (registered predictors, random effects and SESOI ±0.070 log2; H3 bootstrap 200 draws, fewer than registered)

| normalization | H1 estimate | H1 90% CI | H1 verdict | H2 estimate | H2 90% CI | H2 verdict | H3 min D_g | H3 min lower bound | H3 verdict |
|---|---|---|---|---|---|---|---|---|---|
| per verse (registered) | -0.045 | [-0.171, 0.082] | inconclusive | n/a | n/a | n/a | 0.066 | -0.352 | inconclusive |
| per character | 0.376 | [-0.119, 0.871] | inconclusive | n/a | n/a | n/a | 0.154 | -0.258 | inconclusive |
| per whitespace word | 0.249 | [-0.417, 0.914] | inconclusive | n/a | n/a | n/a | -0.640 | -0.904 | inconclusive |
| per UTF-8 byte | 0.101 | [-0.150, 0.352] | inconclusive | n/a | n/a | n/a | 0.835 | 0.338 | supported |


H1: SOV vs SVO, tokenizer A; H2: agglutinative vs fusional, tokenizer B; both adjusted for the writing block. H3: intersection–union test, D_g = writing block's adjusted R² gain minus block g's; the smallest D_g and the smallest one-sided 95% lower bound are shown. Under per byte the outcome subtracts log2 bytes per verse, which the log byte premium covariate largely absorbs.
