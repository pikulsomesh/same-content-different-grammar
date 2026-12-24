# Interim analysis (provisional)

> **Provisional.** Conclusions here are interim looks at an incomplete study. No gate verdict, ranking or hypothesis result is final until every run of its arm is in (see *Arm completeness*). Interim looks do not change the registered plan: this page runs the frozen pipeline (`scripts/analyze.py`, `src/scdg/analysis/`) unchanged on the eligible runs.

Generated 2026-12-24 01:33 UTC by `scripts/interim.py` from `results/` at main `a7ca7f5574`.

Pre-registration tag `prereg-v1`: `3c66f094a4`. Only runs trained from that commit or later are included (held-out test-book results exist only after the tag).

Runs found under results/: 619; included: **619**; left out: 0. Per-run list: [`runs_considered.csv`](runs_considered.csv).

## Arm completeness

| Group | Arm | Eligible runs | State |
|---|---|---|---|
| Bible, 50 languages | bible | 251 / 300 | **partial, provisional** |
| Bible extras (script controls) | bible | 6 / 12 | **partial, provisional** |
| Bible extra translations (G3) | bible-xt | 24 / 24 | complete |
| Bible counterfactual, English (H4) | bible-cf | 59 / 75 | **partial, provisional** |
| Bible counterfactual, Hindi | bible-cf | 0 / 50 | not started |
| Bible counterfactual, Turkish fusion (H2b) | bible-cf | 29 / 30 | **partial, provisional** |
| Synthetic, 50 languages (G3 failed; confirmatory replication of H1-H3) *(later)* | synth | 0 / 300 | not started |
| Synthetic counterfactual, English (H4 replication) *(later)* | synth-cf | 0 / 75 | not started |
| Synthetic counterfactual, Hindi (H4 replication) *(later)* | synth-cf | 0 / 50 | not started |
| Synthetic counterfactual, Turkish fusion (H2b replication) *(later)* | synth-cf | 0 / 30 | not started |
| N-gram baseline, byte 5-gram | bible-ngram | 50 / 50 | complete |
| N-gram baseline, char 5-gram (registered refit) | bible-ngram-char | 50 / 50 | complete |
| Llama-style robustness (12 languages) | bible-llama | 12 / 12 | complete |
| UN 5 MB (G2) | un-5mb | 17 / 18 | **partial, provisional** |
| UN 50 MB | un-50mb | 0 / 18 | not started |
| UN 500 MB (G2), seed 0 | un-500mb | 0 / 6 | not started |
| UN H1b + positive control, 5/50 MB | un-5mb, un-50mb | 0 / 48 | not started |
| UN H1b + positive control, 500 MB seed 0 | un-500mb | 0 / 6 | not started |
| OpenSubtitles 5 MB / S_max (G2 secondary) | os-5mb, os-smax | 38 / 60 | **partial, provisional** |
| UN 500 MB seeds 1-2 (later) *(later)* | un-500mb | 0 / 22 | not started |
| Capacity arm, ~40M at UN 50 MB (secondary, Mac Mini) | un-50mb-40m | 2 / 2 | complete |

## Runs included

| Arm | Tokenizer | Runs | Languages | Language codes |
|---|---|---|---|---|
| bible | bpe | 156 | 52 | aii, amh, arb, arb-latn, azj, ben, cmn, deu, ell, eng, epo, fin, fra, gug, hat, hau, heb, hin, hun, ibo, ind, ipk, jav, jpn, kor, luo, mal, mri, mya, ory, pes, plt, pol, por, quc, quy, rus, som, spa, swh, tam, tel, tgl, tha, tpi, tur, uig, uig-latn, urd, vie, yor, zul |
| bible | byte | 101 | 34 | arb, azj, ben, cmn, deu, ell, eng, fin, fra, heb, hin, hun, ind, jav, jpn, kor, mal, mri, mya, ory, pes, plt, pol, por, rus, spa, tam, tel, tgl, tha, tur, uig, urd, vie |
| bible-cf | bpe | 79 | 16 | eng-cf-case, eng-cf-case_pron, eng-cf-gender_add, eng-cf-head_final, eng-cf-identity, eng-cf-parsenoise, eng-cf-postpositions, eng-cf-relcl_pre, eng-cf-sov, eng-cf-sov_case, eng-cf-sov_case_pron, eng-cf-vso, eng-cf-vso_case, tur-cf-flexive, tur-cf-fusionalize, tur-cf-identity |
| bible-cf | byte | 14 | 3 | tur-cf-flexive, tur-cf-fusionalize, tur-cf-identity |
| bible-llama | bpe | 12 | 12 | arb, cmn, eng, fin, hin, jpn, rus, swh, tam, tgl, tha, tur |
| bible-ngram | byte | 88 | 88 | aii, amh, arb, arb-latn, azj, ben, cmn, cmn__cmnfeb, deu, ell, eng, eng-cf-case, eng-cf-case_pron, eng-cf-consistent_head_final, eng-cf-gender_add, eng-cf-head_final, eng-cf-identity, eng-cf-postpositions, eng-cf-prodrop, eng-cf-relcl_pre, eng-cf-sov, eng-cf-sov_case, eng-cf-sov_case_pron, eng-cf-vso, eng-cf-vso_case, eng-cf-xov, eng__engwebp, epo, fin, fra, gug, hat, hau, heb, hin, hin-cf-gender_remove, hin-cf-head_initial, hin-cf-identity, hin-cf-ipa, hin-cf-prepositions, hin-cf-prodrop, hin-cf-relcl_post, hin-cf-romanize, hin-cf-svo, hin-cf-vso, hin__hin2017, hun, ibo, ind, ind__indags, ipk, jav, jpn, kor, luo, mal, mri, mya, ory, pes, plt, pol, por, quc, quy, rus, som, spa, spa__spaRV1909, swh, swh__swhulb, tam, tam__tam2017, tel, tgl, tha, tpi, tur, tur-cf-flexive, tur-cf-fusionalize, tur-cf-identity, uig, uig-latn, urd, vie, vie__vie1934, yor, zul |
| bible-ngram-char | byte | 88 | 88 | aii, amh, arb, arb-latn, azj, ben, cmn, cmn__cmnfeb, deu, ell, eng, eng-cf-case, eng-cf-case_pron, eng-cf-consistent_head_final, eng-cf-gender_add, eng-cf-head_final, eng-cf-identity, eng-cf-postpositions, eng-cf-prodrop, eng-cf-relcl_pre, eng-cf-sov, eng-cf-sov_case, eng-cf-sov_case_pron, eng-cf-vso, eng-cf-vso_case, eng-cf-xov, eng__engwebp, epo, fin, fra, gug, hat, hau, heb, hin, hin-cf-gender_remove, hin-cf-head_initial, hin-cf-identity, hin-cf-ipa, hin-cf-prepositions, hin-cf-prodrop, hin-cf-relcl_post, hin-cf-romanize, hin-cf-svo, hin-cf-vso, hin__hin2017, hun, ibo, ind, ind__indags, ipk, jav, jpn, kor, luo, mal, mri, mya, ory, pes, plt, pol, por, quc, quy, rus, som, spa, spa__spaRV1909, swh, swh__swhulb, tam, tam__tam2017, tel, tgl, tha, tpi, tur, tur-cf-flexive, tur-cf-fusionalize, tur-cf-identity, uig, uig-latn, urd, vie, vie__vie1934, yor, zul |
| bible-xt | bpe | 24 | 8 | cmn__cmnfeb, eng__engwebp, hin__hin2017, ind__indags, spa__spaRV1909, swh__swhulb, tam__tam2017, vie__vie1934 |
| os-5mb | bpe | 30 | 10 | arb, cmn, eng, fin, fra, hun, pes, rus, spa, tur |
| os-smax | bpe | 8 | 3 | arb, cmn, eng |
| un-50mb-40m | bpe | 2 | 2 | eng-cf-identity, eng-cf-xov |
| un-5mb | bpe | 17 | 6 | arb, cmn, eng, fra, rus, spa |

## Runs left out

_None: every run under results/ is in the analysis._

## Analysis of the included runs


Results `build/interim/results_included` · language table `built from typology/data/features_coded.csv + data/bible/selection.csv` · 613 runs · arms: bible (50 languages), bible-cf (16 counterfactual variants), bible-llama (12 languages), bible-ngram (52 languages, 28 counterfactual variants, 8 extra translations), bible-ngram-char (52 languages, 28 counterfactual variants, 8 extra translations), bible-xt (8 extra translations), os-5mb (10 languages), os-smax (3 languages), un-50mb-40m (2 counterfactual variants), un-5mb (6 languages)

Primary outcome: log2 of the total bits needed to encode each held-out verse at the final checkpoint (prereg section 4). A ranking orders languages by mean log2 bits per verse. Learning speed is the area under the mean-surprisal curve over the 20 checkpoints divided by the final surprisal.

### Decision gate (prereg section 6)

| check | question | value | threshold | passed | status |
|---|---|---|---|---|---|
| G1a | Bible rankings stable across seeds | 0.990 | 0.900 | n/a | incomplete: 33 of 50 registered languages with 3 seeds under both tokenizers |
| G1b | Rankings agree across tokenizers (reported, not a gate) | 0.919 | — | n/a | ok |
| G2 | UN rankings at 5 MB match rankings at 500 MB | — | 0.800 | n/a | incomplete: no un-5mb / un-500mb runs |
| G3 | Translation noise is small relative to language differences | 0.405 | 0.200 | no | ok |


G1a seed pairs: bpe: seed 0 vs 1 0.999; bpe: seed 0 vs 2 1.000; bpe: seed 1 vs 2 0.999; byte: seed 0 vs 1 0.995; byte: seed 0 vs 2 0.990; byte: seed 1 vs 2 0.992

G2 OpenSubtitles (reported, not the gate), os-5mb vs os-smax: rho 1.000 over 3 languages, **provisional**: seed 0 only at one size: seed-0 rankings compared, no seed interval; one adjacent swap gives 0.50.

G3: between-translation variance 0.00726, between-language variance 0.01067, 8 languages with extra translations: cmn (main edition 1919; extra cmn__cmnfeb); eng (main edition 2018; extra eng__engwebp); hin (main edition 2019; extra hin__hin2017); ind (main edition 2021; extra ind__indags); spa (main edition 2020; extra spa__spaRV1909); swh (main edition 2018; extra swh__swhulb); tam (main edition 2022; extra tam__tam2017); vie (main edition 2015; extra vie__vie1934).

G3 (brief's version, reported): translation-style eta squared 0.100.

**Outcome:** `G1a_or_G3_fails`. Generate the full 50-language synthetic corpus.

Writing-residualized gate values (reported, not gating; rankings replaced by residuals of the writing-system model): G1a 0.979 (log byte premium + script type + space separation); G2 n/a (no UN runs).

Neural vs n-gram compression baseline rankings (Spearman rho): bpe vs bible-ngram-char 0.719 (50 languages); byte vs bible-ngram-char 0.765 (34 languages); bpe vs bible-ngram 0.684 (50 languages); byte vs bible-ngram 0.795 (34 languages).

Llama-style robustness (exploratory): Spearman rho of the Llama-style ranking against the GPT-2 ranking: bible-llama vs bible (bpe) 0.993 (12 languages).

Capacity arm (prereg section 5, secondary): the H1b contrast (variant − identity, UN English, mean log2 bits per sentence) with the larger model, beside the 10M model at the same data size. Never pooled into H1b; with one seed there is no interval.

| arm | model | variant | seeds | d | ci | seeds_10M | d_10M | ci_10M | d_minus_10M |
|---|---|---|---|---|---|---|---|---|---|
| un-50mb-40m | 40M | xov | 1 | 0.060 | [n/a, n/a] | 0 | n/a | [n/a, n/a] | n/a |

Same-text script controls (outside the sample; bits per verse, seed means, final checkpoint):

| lang | twin | tokenizer | n_seeds | bits_per_verse | twin_bits_per_verse | diff | log2_ratio |
|---|---|---|---|---|---|---|---|
| arb-latn | arb | bpe | 3 | 290.704 | 286.145 | 4.559 | 0.023 |
| uig-latn | uig | bpe | 3 | 290.443 | 287.015 | 3.428 | 0.017 |

### Registered hypothesis tests (R, lme4 + lmerTest)

R version 4.3.3 (2024-02-29), lme4 1.1.35.1, lmerTest 3.1.3. SESOI ±0.07 log2 bits (about 5%). Verdicts: supported / refuted / inconclusive, as defined in prereg section 5.

| hypothesis | verdict |
|---|---|
| H1 | inconclusive (low-powered) |
| H1b | not run |
| H2 | inconclusive (low-powered) |
| H2b | supported |
| H3 | inconclusive |
| H4 | inconclusive |


#### H1: SOV vs SVO changes final verse surprisal by less than 5%

- Primary (SOV − SVO, adjusted for writing system): estimate 0.092 log2 bits (6.5%), 90% CI [0.007, 0.176], 95% CI [-0.010, 0.193], Satterthwaite df 38.0, TOST p 0.665 → **inconclusive**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (bobyqa): estimate 0.092, 90% CI [0.007, 0.176], 95% CI [-0.010, 0.193] → inconclusive.
- Realized writing-adjusted residual SD (language level, as in the power simulation): 0.119 for this model; rule value 0.119 vs threshold 0.07 → **low-powered**: an inconclusive verdict is expected, not evidence; the word-order claim rests on H1b and the Bible SOV counterfactual, the morphology claim on H2b.
- VIF of word order in the primary model: 2.02
- Secondary, unadjusted: estimate 0.106 log2 bits (7.6%), 90% CI [0.041, 0.172], 95% CI [0.028, 0.185], Satterthwaite df 44.0, TOST p 0.821 → **refuted**. Model: default optimizer, singular fit; singular fit, but not in the family term (family SD > 0); kept as fitted.
- Secondary, also adjusted for morphology: estimate -0.072 log2 bits (-4.9%), 90% CI [-0.195, 0.051], 95% CI [-0.220, 0.076], Satterthwaite df 32.0, TOST p 0.512 → **inconclusive**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate -0.072, 90% CI [-0.195, 0.051], 95% CI [-0.220, 0.076] → inconclusive.
- Secondary, tokenizer B: estimate -0.088 log2 bits (-5.9%), 90% CI [-0.192, 0.016], 95% CI [-0.213, 0.037], Satterthwaite df 23.0, TOST p 0.615 → **inconclusive**. Model: bobyqa; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate -0.088, 90% CI [-0.192, 0.016], 95% CI [-0.213, 0.037] → inconclusive.
- Robustness, language means, (1|family): estimate 0.092; wild cluster bootstrap (Rademacher, family level, 17 families; OLS estimate 0.092, CR1 SE 0.050) 95% CI [-0.011, 0.193], 90% CI [0.011, 0.175], WCR p 0.112 (2000 draws, 0 failed); leave-one-family-out range [0.061, 0.117]; families that move the result across a bound or zero: Eskimo-Aleut.
- Robustness, without the high-risk editions: estimate 0.116 log2 bits (8.3%), 90% CI [0.030, 0.201], 95% CI [0.013, 0.218], Satterthwaite df 31.0, TOST p 0.814 → **refuted**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate 0.116, 90% CI [0.030, 0.201], 95% CI [0.013, 0.218] → refuted.
- Sensitivity, without languages that have any `not coded` feature: estimate -0.006 log2 bits (-0.4%), 90% CI [-0.143, 0.131], 95% CI [-0.172, 0.160], Satterthwaite df 16.0, TOST p 0.213 → **inconclusive**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate -0.006, 90% CI [-0.142, 0.130], 95% CI [-0.172, 0.160] → inconclusive.
- Robustness, without editions published before 1950: estimate 0.113 log2 bits (8.1%), 90% CI [0.023, 0.202], 95% CI [0.005, 0.220], Satterthwaite df 32.0, TOST p 0.788 → **refuted**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate 0.113, 90% CI [0.023, 0.202], 95% CI [0.005, 0.220] → refuted.
- Exploratory (not registered), without languages whose Goldfish model may have seen Bible text: estimate 0.103 log2 bits (7.4%), 90% CI [-0.043, 0.249], 95% CI [-0.075, 0.281], Satterthwaite df 14.0, TOST p 0.652 → **inconclusive**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate 0.103, 90% CI [-0.043, 0.249], 95% CI [-0.075, 0.281] → inconclusive.
- Sensitivity, writing block: primary block + log2 grapheme inventory: estimate 0.109 log2 bits (7.9%), 90% CI [0.025, 0.194], 95% CI [0.008, 0.210], Satterthwaite df 37.8, TOST p 0.783 → **refuted**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate 0.109, 90% CI [0.025, 0.194], 95% CI [0.008, 0.211] → refuted.
- Sensitivity, writing block: log byte premium + log2 grapheme inventory + space separation (no script type): estimate 0.095 log2 bits (6.8%), 90% CI [0.015, 0.175], 95% CI [-0.001, 0.191], Satterthwaite df 41.0, TOST p 0.702 → **inconclusive**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (bobyqa): estimate 0.095, 90% CI [0.015, 0.175], 95% CI [-0.001, 0.191] → inconclusive.

#### H1b: word order across UN data sizes

Not run: no UN English identity and verb-final/S-O-V-X runs

#### H2: Agglutinative and fusional languages differ by less than 5% with byte-level input

- Primary (agglutinative − fusional, bytes, adjusted for writing system): estimate 0.053 log2 bits (3.8%), 90% CI [-0.022, 0.129], 95% CI [-0.038, 0.145], Satterthwaite df 22.0, TOST p 0.356 → **inconclusive**. Model: default optimizer.
- Realized writing-adjusted residual SD (language level, as in the power simulation): 0.106 for this model; rule value 0.119 vs threshold 0.07 → **low-powered**: an inconclusive verdict is expected, not evidence; the word-order claim rests on H1b and the Bible SOV counterfactual, the morphology claim on H2b.
- Secondary, tokenizer A: estimate 0.044 log2 bits (3.1%), 90% CI [-0.022, 0.110], 95% CI [-0.035, 0.123], Satterthwaite df 35.3, TOST p 0.256 → **inconclusive**. Model: default optimizer, singular fit; singular fit, but not in the family term (family SD > 0); kept as fitted.
- Secondary, Grambank flexivity (28 languages with ≥10 coded features): 0.094 log2 bits per unit flexivity (0-1), 95% CI [-0.168, 0.357].
- Secondary, morphology × tokenizer: gap under BPE 0.047, change under bytes -0.014 (one-sided 95% bound 0.032); gap shrinks: **no**. Model: default optimizer.
- Robustness, language means, (1|family): estimate 0.053; wild cluster bootstrap (Rademacher, family level, 11 families; OLS estimate 0.053, CR1 SE 0.039) 95% CI [-0.017, 0.127], 90% CI [-0.003, 0.109], WCR p 0.357 (2000 draws, 0 failed); leave-one-family-out range [0.040, 0.079]; families that move the result across a bound or zero: Koreanic.
- Robustness, without the high-risk editions: estimate 0.147 log2 bits (10.8%), 90% CI [-0.005, 0.300], 95% CI [-0.053, 0.348], Satterthwaite df 3.6, TOST p 0.835 → **inconclusive**. Model: default optimizer.
- Robustness 5, without low-confidence morphology codings: estimate 0.028 log2 bits (2.0%), 90% CI [-0.061, 0.117], 95% CI [-0.080, 0.136], Satterthwaite df 17.9, TOST p 0.212 → **inconclusive**. Model: bobyqa.
- Sensitivity, without languages that have any `not coded` feature: estimate 0.052 log2 bits (3.7%), 90% CI [-0.084, 0.189], 95% CI [-0.116, 0.221], Satterthwaite df 10.0, TOST p 0.410 → **inconclusive**. Model: default optimizer.
- Robustness, without editions published before 1950: estimate 0.141 log2 bits (10.3%), 90% CI [-0.032, 0.315], 95% CI [-0.074, 0.357], Satterthwaite df 8.3, TOST p 0.766 → **inconclusive**. Model: default optimizer.
- Exploratory (not registered), without languages whose Goldfish model may have seen Bible text: estimate 0.042 log2 bits (2.9%), 90% CI [-0.947, 1.031], 95% CI [-1.473, 1.557], Satterthwaite df 1.8, TOST p 0.468 → **inconclusive**. Model: bobyqa.
- Sensitivity, writing block: primary block + log2 grapheme inventory: estimate 0.062 log2 bits (4.4%), 90% CI [-0.011, 0.136], 95% CI [-0.027, 0.151], Satterthwaite df 21.0, TOST p 0.428 → **inconclusive**. Model: default optimizer; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate 0.062, 90% CI [-0.011, 0.136], 95% CI [-0.027, 0.151] → inconclusive.
- Sensitivity, writing block: log byte premium + log2 grapheme inventory + space separation (no script type): estimate 0.052 log2 bits (3.7%), 90% CI [-0.019, 0.124], 95% CI [-0.034, 0.138], Satterthwaite df 25.0, TOST p 0.338 → **inconclusive**. Model: default optimizer; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate 0.052, 90% CI [-0.019, 0.124], 95% CI [-0.034, 0.138] → inconclusive.

#### H2b: Fusionalizing Turkish changes final surprisal by less than 5%

- Primary (fusionalized − identity, tokenizer A, 5 seeds): estimate 0.015 log2 bits (1.1%), 90% CI [0.011, 0.019], 95% CI [0.010, 0.020], Satterthwaite df 4.0, TOST p 0.000 → **supported**. Model: default optimizer.
- Secondary, tokenizer B: estimate 0.042 log2 bits (2.9%), 90% CI [0.032, 0.052], 95% CI [0.029, 0.055], Satterthwaite df 4.0, TOST p 0.002 → **supported**. Model: default optimizer.
- Tokenizer A gives the verdict, bytes are reported beside it: the two verdicts agree or bytes were not run.
- Secondary variant flexive − identity, tokenizer A: estimate 0.054 log2 bits (3.8%), 90% CI [0.051, 0.057], 95% CI [0.050, 0.057], Satterthwaite df 6052.0, TOST p 0.000 → **supported**. Model: default optimizer, singular fit.
- Secondary variant flexive − identity, tokenizer B: estimate 0.086 log2 bits (6.1%), 90% CI [0.077, 0.094], 95% CI [0.075, 0.096], Satterthwaite df 7.0, TOST p 0.996 → **refuted**. Model: default optimizer, singular fit.
- Secondary variant flexive: tokenizer-dependent (BPE and byte verdicts differ).

#### H3: The writing-system block adds more explained variance than each grammatical block

- Gain in adjusted marginal R² over controls: writing 0.118, syntax 0.072, morphology 0.161, pragmatics -0.004.
- Intersection–union test: D_g = writing − g for each grammatical block, one-sided 95% lower bound from a language-level bootstrap (2000 draws, 0 failed, 49 languages); supported if every lower bound is above 0, refuted if a Holm-adjusted D_g is below 0.
| block | D_g | lower95_one_sided | p_holm | upper_holm |
|---|---|---|---|---|
| syntax | 0.046 | -0.376 | 0.963 | 0.276 |
| morphology | -0.042 | -0.349 | 0.963 | 0.286 |
| pragmatics | 0.122 | -0.167 | 0.963 | 0.330 |

- Verdict: **inconclusive**.
- Sensitivity, two-stage family bootstrap (500 draws, 10 failed): lower bounds syntax -0.513, morphology -0.372, pragmatics -0.317 → inconclusive.
- Blocks: writing = log_bp, script_type, space_separated; syntax = word_order, adposition_order, relclause_order; morphology = morphology, gender, case; pragmatics = pro_drop, politeness_pronouns, evidentiality
- Terms with VIF > 5 in the all-blocks model: log_bp 8.1, script_type 8.8, space_separated 6.0, word_order 11.9, adposition_order 10.5, relclause_order 13.0, morphology 11.5, case 6.5, politeness_pronouns 10.4, evidentiality 9.5.
- Secondary, tokenizer B: D_g syntax 0.369, morphology 0.207, pragmatics 0.202; one-sided 95% lower bounds syntax -0.034, morphology -0.037, pragmatics -0.048 → inconclusive.
- Sensitivity, without languages that have any `not coded` feature (27 languages): D_g syntax 0.431, morphology 0.171, pragmatics 0.356; one-sided 95% lower bounds syntax -0.093, morphology -0.151, pragmatics -0.093 → inconclusive.
- Sensitivity, without the languages whose byte premium was computed from the Bible (43 languages): D_g syntax 0.309, morphology 0.129, pragmatics 0.294; one-sided 95% lower bounds syntax -0.153, morphology -0.238, pragmatics -0.110 → inconclusive.
- Sensitivity, exploratory, without languages whose Goldfish model may have seen Bible text (25 languages): D_g syntax -0.303, morphology -0.056, pragmatics 0.077; one-sided 95% lower bounds syntax -0.652, morphology -0.513, pragmatics -0.439 → inconclusive.
- Sensitivity, writing block: primary block + log2 grapheme inventory: D_g syntax 0.055, morphology -0.033, pragmatics 0.131; one-sided 95% lower bounds syntax -0.377, morphology -0.343, pragmatics -0.154 → inconclusive.
- Sensitivity, writing block: log byte premium + log2 grapheme inventory + space separation (no script type): D_g syntax 0.063, morphology -0.025, pragmatics 0.139; one-sided 95% lower bounds syntax -0.376, morphology -0.389, pragmatics -0.157 → inconclusive.

#### Exploratory (not registered): naturalness adjustment

Goldfish naturalness gap (bits per byte on Bible text minus web text) added as a control. Mean gap no exposure 0.045, possible Bible exposure -0.104.
- gap + exposure indicator + interaction (46 languages):
  - H1 SOV − SVO: estimate 0.021 log2 bits (1.5%), 90% CI [-0.068, 0.111], 95% CI [-0.087, 0.129], Satterthwaite df 23.3, TOST p 0.179 → **inconclusive**. Model: default optimizer, singular fit; singular fit, but not in the family term (family SD > 0); kept as fitted.
  - H2 agglutinative − fusional: estimate 0.101 log2 bits (7.2%), 90% CI [-0.068, 0.269], 95% CI [-0.112, 0.314], Satterthwaite df 5.7, TOST p 0.633 → **inconclusive**. Model: default optimizer.
  - H3: D_g syntax 0.249, morphology 0.147, pragmatics 0.240; one-sided 95% lower bounds syntax -0.189, morphology -0.137, pragmatics -0.150 → inconclusive
- gap only, without the languages whose Goldfish data may include Bible text (22 languages):
  - H1 SOV − SVO: estimate -0.097 log2 bits (-6.5%), 90% CI [-0.222, 0.028], 95% CI [-0.251, 0.056], Satterthwaite df 10.0, TOST p 0.649 → **inconclusive**. Model: default optimizer, singular fit; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (default optimizer): estimate -0.097, 90% CI [-0.222, 0.028], 95% CI [-0.251, 0.056] → inconclusive.
  - H2 agglutinative − fusional: estimate 0.020 log2 bits (1.4%), 90% CI [-0.937, 0.977], 95% CI [-1.468, 1.508], Satterthwaite df 1.7, TOST p 0.440 → **inconclusive**. Model: default optimizer.
  - H3: D_g syntax 0.363, morphology 0.071, pragmatics 0.535; one-sided 95% lower bounds syntax -0.501, morphology -0.244, pragmatics -0.347 → inconclusive

#### H4: At least one information-preserving transform converges within 5% but changes learning speed

| base | transform | cls | final_diff | ci90 | converges | auc_diff | speed_sesoi | p_holm | ci_holm | speed_effect |
|---|---|---|---|---|---|---|---|---|---|---|
| eng | case | exploratory (not a registered single-feature transform) | 0.014 | [0.011, 0.016] | yes | 0.006 | 0.019 | — | n/a | no |
| eng | case_pron | confirmatory | 0.017 | [0.014, 0.020] | yes | 0.007 | 0.019 | 0.004 | [0.003, 0.010] | no |
| eng | gender_add | confirmatory | 0.040 | [0.037, 0.043] | yes | 0.008 | 0.019 | 0.000 | [0.006, 0.010] | no |
| eng | head_final | confirmatory | 0.043 | [0.040, 0.047] | yes | -0.003 | 0.019 | 0.179 | [-0.007, 0.002] | no |
| eng | parsenoise | exploratory (not a registered single-feature transform) | 0.041 | [0.037, 0.046] | yes | -0.004 | 0.019 | — | n/a | no |
| eng | postpositions | exploratory (one component of the head-direction flip) | 0.034 | [0.031, 0.036] | yes | -0.002 | 0.019 | — | n/a | no |
| eng | relcl_pre | exploratory (one component of the head-direction flip) | 0.018 | [0.015, 0.020] | yes | -0.003 | 0.019 | — | n/a | no |
| eng | sov | confirmatory | 0.039 | [0.036, 0.042] | yes | -0.005 | 0.019 | 0.000 | [-0.006, -0.003] | no |
| eng | sov_case | exploratory (not a registered single-feature transform) | 0.050 | [0.047, 0.054] | yes | 0.003 | 0.019 | — | n/a | no |
| eng | sov_case_pron | 2x2 cell for H4 signed prediction 3 (not a Holm member) | 0.058 | [0.055, 0.061] | yes | 0.003 | 0.019 | — | n/a | no |
| eng | vso | confirmatory | 0.022 | [0.019, 0.025] | yes | -0.002 | 0.019 | 0.039 | [-0.003, -0.000] | no |
| eng | vso_case | exploratory (not a registered single-feature transform) | 0.038 | [0.035, 0.041] | yes | 0.006 | 0.019 | — | n/a | no |
| tur | flexive | H2b secondary (registered) | 0.054 | [0.051, 0.057] | yes | 0.003 | 0.019 | — | n/a | no |
| tur | fusionalize | H2b (separate registered claim) | 0.015 | [0.011, 0.019] | yes | 0.002 | 0.019 | — | n/a | no |


0 of 5 confirmatory transforms converge and change speed → **inconclusive**. Speed SESOI: Holm-adjusted CI of the AUC difference entirely beyond +/-2% of the identity control's mean normalized AUC. Step 2 is tested only for transforms that pass step 1; exploratory transforms show unadjusted values. The forest plot (fig5) is the main H4 result; this existence verdict is secondary to it.

Signed predictions (one-sided, same speed SESOI):

| prediction | status | auc_diff | one_sided_bound | threshold | verdict |
|---|---|---|---|---|---|
| core SOV English learns slower than identity | confirmatory | -0.005 | -0.006 | 0.019 | not supported |
| harmonic_no_slower_than_sov | exploratory (variant below the 70% parser-agreement threshold) | — | — | — | not run |
| case marking reduces the SOV speed cost (negative interaction) | confirmatory | 0.001 | 0.003 | 0.019 | not supported |

Both steps use (1|verse) + (1|seed) + (1|variant:seed), so runs, not verses, are the replicates.

#### Secondary: H1–H3 relative to the n-gram baseline

Outcome = log2 neural bits − log2 n-gram bits per verse. The character 5-gram (`y_ngram_char`) is the registered refit; the byte 5-gram (`y_ngram`) is reported but is not script-neutral.

- y_ngram: H1 SOV − SVO: estimate 0.102 log2 bits (7.3%), 90% CI [0.034, 0.170], 95% CI [0.020, 0.184], Satterthwaite df 35.1, TOST p 0.784 → **refuted**. Model: default optimizer, singular fit; singular fit, but not in the family term (family SD > 0); kept as fitted.
- y_ngram: H2 agglutinative − fusional: estimate 0.016 log2 bits (1.1%), 90% CI [-0.114, 0.146], 95% CI [-0.141, 0.173], Satterthwaite df 18.6, TOST p 0.241 → **inconclusive**. Model: bobyqa.
- y_ngram: H3 D_g syntax 0.741, morphology 0.763, pragmatics 0.951; one-sided 95% lower bounds syntax 0.463, morphology 0.494, pragmatics 0.645 → supported.
- y_ngram_char: H1 SOV − SVO: estimate 0.027 log2 bits (1.9%), 90% CI [-0.046, 0.101], 95% CI [-0.060, 0.115], Satterthwaite df 35.5, TOST p 0.167 → **inconclusive**. Model: default optimizer, singular fit; singular fit, but not in the family term (family SD > 0); kept as fitted.
- y_ngram_char: H2 agglutinative − fusional: estimate 0.025 log2 bits (1.7%), 90% CI [-0.066, 0.116], 95% CI [-0.084, 0.134], Satterthwaite df 21.7, TOST p 0.201 → **inconclusive**. Model: default optimizer.
- y_ngram_char: H3 D_g syntax -0.070, morphology 0.081, pragmatics 0.153; one-sided 95% lower bounds syntax -0.335, morphology -0.134, pragmatics -0.058 → inconclusive.

#### Secondary: test bits at the dev-best checkpoint

- H1 SOV − SVO: estimate 0.091 log2 bits (6.5%), 90% CI [0.005, 0.176], 95% CI [-0.012, 0.193], Satterthwaite df 38.0, TOST p 0.658 → **inconclusive**. Model: default optimizer, singular fit; singular fit, but not in the family term (family SD > 0); kept as fitted.
- H2 agglutinative − fusional: estimate 0.053 log2 bits (3.8%), 90% CI [-0.023, 0.129], 95% CI [-0.038, 0.145], Satterthwaite df 22.0, TOST p 0.354 → **inconclusive**. Model: default optimizer; original fit singular: refitted without (1|family); verdict from the refit, both reported. Singular original fit (dropped seed-within-language intercept): estimate 0.053, 90% CI [-0.023, 0.129], 95% CI [-0.038, 0.145] → inconclusive.
- H3 D_g syntax 0.047, morphology -0.038, pragmatics 0.126; one-sided 95% lower bounds syntax -0.396, morphology -0.389, pragmatics -0.159 → inconclusive.

#### Coding sensitivity (prereg section 7)

| change | languages | H1 | H2 | H3 | coding_sensitive |
|---|---|---|---|---|---|
| family: alternative coding (hat, tpi) | hat, tpi | inconclusive | inconclusive | inconclusive | none |
| script_type: alternative coding (aii) | aii | inconclusive | inconclusive | inconclusive | none |
| case: alternative coding (mya) | mya | inconclusive | inconclusive | inconclusive | none |
| morphology: alternative coding (ben, ory, pes, hau, luo) | ben, ory, pes, hau, luo | inconclusive | inconclusive | inconclusive | none |


_R models took 2198 s._


### Coding notes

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

### Rankings (bible, mean log2 bits per verse; seed-bootstrap 95% rank interval) — exploratory

| lang | rank (bpe) | rank (byte) |
|---|---|---|
| gug | 1 [1–1] | nan [nan–nan] |
| tpi | 2 [2–2] | nan [nan–nan] |
| mri | 3 [3–3] | 2 [1–2] |
| kor | 4 [4–4] | 1 [1–2] |
| aii | 5 [5–5] | nan [nan–nan] |
| epo | 6 [6–6] | nan [nan–nan] |
| yor | 7 [7–7] | nan [nan–nan] |
| hau | 8 [8–8] | nan [nan–nan] |
| zul | 9 [9–9] | nan [nan–nan] |
| ory | 10 [10–10] | 12 [12–13] |
| cmn | 11 [11–12] | 7 [7–8] |
| spa | 12 [11–12] | 5 [4–5] |
| hat | 13 [13–13] | nan [nan–nan] |
| tur | 14 [14–14] | 4 [3–4] |
| tgl | 15 [15–15] | 6 [6–6] |
| fra | 16 [16–16] | 9 [9–10] |
| plt | 17 [17–18] | 3 [3–5] |
| swh | 18 [17–19] | nan [nan–nan] |
| vie | 19 [18–19] | 19 [19–19] |
| amh | 20 [20–21] | nan [nan–nan] |
| luo | 21 [21–23] | nan [nan–nan] |
| ell | 22 [20–23] | 15 [13–18] |
| azj | 23 [21–23] | 8 [7–8] |
| rus | 24 [24–24] | 11 [11–11] |
| ibo | 25 [25–26] | nan [nan–nan] |
| eng | 26 [25–26] | 13 [12–15] |
| urd | 27 [27–28] | 21 [21–23] |
| por | 28 [27–28] | 10 [9–10] |
| som | 29 [29–29] | nan [nan–nan] |
| hin | 30 [30–30] | 23 [20–24] |
| quy | 31 [31–32] | nan [nan–nan] |
| jpn | 32 [31–33] | 14 [12–17] |
| deu | 33 [32–33] | 17 [16–18] |
| hun | 34 [34–34] | 16 [14–16] |
| tel | 35 [35–35] | 22 [21–24] |
| ben | 36 [36–36] | 25 [25–26] |
| jav | 37 [37–38] | 26 [25–27] |
| fin | 38 [37–38] | 18 [16–18] |
| pol | 39 [39–40] | 24 [22–24] |
| tha | 40 [39–40] | 20 [20–21] |
| mal | 41 [41–41] | 28 [28–29] |
| tam | 42 [42–42] | 30 [30–31] |
| quc | 43 [43–43] | nan [nan–nan] |
| ind | 44 [44–44] | 32 [32–32] |
| arb | 45 [45–45] | 29 [28–29] |
| uig | 46 [46–46] | 31 [30–31] |
| heb | 47 [47–47] | 27 [26–27] |
| ipk | 48 [48–48] | nan [nan–nan] |
| pes | 49 [49–49] | 33 [33–34] |
| mya | 50 [50–50] | 34 [33–34] |


### Counterfactual effects, descriptive (run-level Welch intervals; the registered test is H4 above)

| tokenizer | base | variant | cls | control | n_seeds | d_mean_log2_bits | p_mean_log2_bits | d_auc_norm | p_auc_norm |
|---|---|---|---|---|---|---|---|---|---|
| bpe | eng | case | exploratory (not a registered single-feature transform) | identity | 5 | 0.014 | 0.000 | 0.006 | 0.000 |
| bpe | eng | case_pron | confirmatory | identity | 5 | 0.017 | 0.000 | 0.006 | 0.000 |
| bpe | eng | gender_add | confirmatory | identity | 5 | 0.040 | 0.000 | 0.007 | 0.000 |
| bpe | eng | head_final | confirmatory | identity | 5 | 0.043 | 0.000 | -0.003 | 0.038 |
| bpe | eng | parsenoise | exploratory (not a registered single-feature transform) | identity | 5 | 0.041 | 0.000 | -0.004 | 0.014 |
| bpe | eng | postpositions | exploratory (one component of the head-direction flip) | identity | 5 | 0.034 | 0.000 | -0.002 | 0.054 |
| bpe | eng | relcl_pre | exploratory (one component of the head-direction flip) | identity | 5 | 0.018 | 0.000 | -0.002 | 0.030 |
| bpe | eng | sov | confirmatory | identity | 5 | 0.039 | 0.000 | -0.004 | 0.004 |
| bpe | eng | sov_case | exploratory (not a registered single-feature transform) | identity | 5 | 0.050 | 0.000 | 0.003 | 0.008 |
| bpe | eng | sov_case_pron | 2x2 cell for H4 signed prediction 3 (not a Holm member) | identity | 5 | 0.058 | 0.000 | 0.003 | 0.009 |
| bpe | eng | vso | confirmatory | identity | 5 | 0.022 | 0.000 | -0.001 | 0.325 |
| bpe | eng | vso_case | exploratory (not a registered single-feature transform) | identity | 4 | 0.038 | 0.000 | 0.006 | 0.001 |
| bpe | tur | flexive | H2b secondary (registered) | identity | 5 | 0.054 | 0.000 | 0.003 | 0.022 |
| bpe | tur | fusionalize | H2b (separate registered claim) | identity | 5 | 0.015 | 0.001 | 0.002 | 0.353 |
| byte | tur | flexive | H2b secondary (registered) | identity | 4 | 0.086 | 0.000 | 0.002 | 0.382 |
| byte | tur | fusionalize | H2b (separate registered claim) | identity | 5 | 0.042 | 0.000 | 0.002 | 0.289 |


### Which verses are hard everywhere? — exploratory, not registered

bible, tokenizer bpe, 50 languages x 673 shared test verses. Per-content difficulty S = log2 bits centred within language, minus the within-language fit on content length (cross-language mean of centred log2 bytes). Proper-noun density: from /home/runner/work/same-content-different-grammar/same-content-different-grammar/data/bible/verse_meta.csv (673 verses matched). Definitions and thresholds: `src/scdg/analysis/verses.py`; content types: `data/bible/verse_sections.csv` (provisional).

- Cross-language agreement of S: mean pairwise Spearman rho 0.395 (median 0.395, min 0.152); within family 0.416, between families 0.393. Total difficulty D (length included): 0.865.
- Split-half reliability of verse means across languages (Spearman-Brown) 0.963; seed noise ceiling within a language 0.970; share of S variance that is shared across languages 0.464. verse means, bpe vs byte rho 0.919.
- **22 verses hard everywhere** (top quintile of S in >= 75% of languages); **125 hard in some** (top quintile in >= 20% and bottom half in >= 25%); 303 verse-language pairs more than 3 robust SDs harder than the verse's cross-language mean.

Hardest verses everywhere:

| verse_id | content_type | mean_S | share_langs_top_quintile |
|---|---|---|---|
| JAS 3:11 | exhortation | 0.709 | 0.880 |
| PHP 4:2 | exhortation | 0.671 | 0.960 |
| 1PE 3:3 | exhortation | 0.628 | 0.900 |
| JAS 5:2 | exhortation | 0.548 | 0.820 |
| GAL 4:10 | argument | 0.530 | 0.780 |
| COL 4:14 | names_lists | 0.519 | 0.840 |
| 1TH 5:19 | exhortation | 0.514 | 0.800 |
| 1PE 1:24 | exhortation | 0.505 | 0.840 |
| 1PE 5:8 | exhortation | 0.500 | 0.860 |
| JAS 3:5 | exhortation | 0.490 | 0.840 |
| JAS 3:4 | exhortation | 0.489 | 0.780 |
| JAS 3:8 | exhortation | 0.481 | 0.860 |
| JAS 4:9 | exhortation | 0.469 | 0.800 |
| EPH 5:4 | exhortation | 0.468 | 0.800 |
| EPH 4:23 | exhortation | 0.462 | 0.760 |


Most language-specific hard verses:

| verse_id | content_type | mean_S | sd_S_across_langs | share_langs_top_quintile |
|---|---|---|---|---|
| COL 2:22 | argument | 0.197 | 0.497 | 0.380 |
| COL 2:9 | argument | 0.175 | 0.416 | 0.500 |
| EPH 5:13 | exhortation | -0.014 | 0.413 | 0.220 |
| PHP 3:14 | argument | 0.244 | 0.403 | 0.440 |
| JAS 2:17 | argument | 0.035 | 0.400 | 0.260 |
| 1PE 2:22 | exhortation | 0.040 | 0.386 | 0.320 |
| 1PE 2:1 | exhortation | 0.156 | 0.380 | 0.380 |
| GAL 4:26 | argument | 0.190 | 0.377 | 0.280 |
| PHP 4:13 | narrative | 0.011 | 0.369 | 0.200 |
| GAL 4:11 | argument | 0.045 | 0.366 | 0.320 |


Languages with the most language-specific hard verses:

| lang | family | n_language_specific_hard |
|---|---|---|
| heb | Afro-Asiatic | 30 |
| plt | Austronesian | 22 |
| jav | Austronesian | 22 |
| ind | Austronesian | 22 |
| pes | Indo-European | 21 |
| ipk | Eskimo-Aleut | 16 |
| vie | Austroasiatic | 16 |
| mya | Sino-Tibetan | 14 |
| gug | Tupian | 14 |
| quc | Mayan | 13 |


By content type:

| content_type | n | mean_S | mean_D | sd_S_across_langs | share_hard_everywhere |
|---|---|---|---|---|---|
| argument | 212 | -0.035 | 0.134 | 0.255 | 0.009 |
| exhortation | 324 | 0.064 | -0.042 | 0.263 | 0.056 |
| names_lists | 46 | -0.220 | -0.288 | 0.283 | 0.022 |
| narrative | 91 | -0.034 | -0.019 | 0.252 | 0.011 |


Verse-level OLS (HC3 SEs; continuous predictors per 1 SD; content type vs `argument`). Outcomes: mean_S per-content difficulty, sd_S_across_langs language-specificity:

| outcome | term | coef | ci_lo | ci_hi | p | n | r2 |
|---|---|---|---|---|---|---|---|
| mean_S | const | -0.045 | -0.070 | -0.019 | 0.001 | 673 | 0.159 |
| mean_S | log2_length | 0.057 | 0.030 | 0.083 | 0.000 | 673 | 0.159 |
| mean_S | proper_noun_density | 0.012 | -0.009 | 0.032 | 0.267 | 673 | 0.159 |
| mean_S | translation_freedom | 0.079 | 0.056 | 0.103 | 0.000 | 673 | 0.159 |
| mean_S | content_type=exhortation | 0.111 | 0.076 | 0.146 | 0.000 | 673 | 0.159 |
| mean_S | content_type=narrative | 0.016 | -0.029 | 0.061 | 0.490 | 673 | 0.159 |
| mean_S | content_type=names_lists | -0.161 | -0.306 | -0.015 | 0.030 | 673 | 0.159 |
| sd_S_across_langs | const | 0.261 | 0.256 | 0.266 | 0.000 | 673 | 0.558 |
| sd_S_across_langs | log2_length | -0.018 | -0.023 | -0.012 | 0.000 | 673 | 0.558 |
| sd_S_across_langs | proper_noun_density | -0.002 | -0.006 | 0.002 | 0.309 | 673 | 0.558 |
| sd_S_across_langs | translation_freedom | 0.035 | 0.030 | 0.040 | 0.000 | 673 | 0.558 |
| sd_S_across_langs | content_type=exhortation | -0.006 | -0.012 | 0.001 | 0.109 | 673 | 0.558 |
| sd_S_across_langs | content_type=narrative | -0.001 | -0.009 | 0.008 | 0.891 | 673 | 0.558 |
| sd_S_across_langs | content_type=names_lists | 0.030 | 0.001 | 0.058 | 0.045 | 673 | 0.558 |


### Figures (exploratory displays)

![figures/fig1_learning_curves.png](analysis/figures/fig1_learning_curves.png)

![figures/fig2_rankings.png](analysis/figures/fig2_rankings.png)

![figures/fig3_tokenizer_agreement.png](analysis/figures/fig3_tokenizer_agreement.png)

![figures/fig4b_scale_opensubtitles.png](analysis/figures/fig4b_scale_opensubtitles.png)

![figures/fig5_counterfactual.png](analysis/figures/fig5_counterfactual.png)

![figures/fig6_ngram_baseline.png](analysis/figures/fig6_ngram_baseline.png)

![figures/fig7_verse_difficulty.png](analysis/figures/fig7_verse_difficulty.png)


_Built in 2524.7 s._


### Other cost normalizations — exploratory (not registered)

The registered outcome is log2 bits per held-out verse. Here each verse's bits are divided by its length in characters (code points), whitespace words or UTF-8 bytes before taking log2 and averaging over verses; the same languages, seeds, verses and models are used. Rank agreement is Spearman rho of seed-mean values against the registered per-verse ranking (95% interval: language bootstrap); Esperanto is left out as in H1–H3. Per word leaves out languages written without spaces (cmn, jpn, mya, tha).

Unit counts: covariates.csv (NT means) (49 languages).

**Agreement with the registered ranking**

| arm | tokenizer | normalization | n_langs | spearman_rho | rho_lo | rho_hi | kendall_tau | max_rank_shift | top_movers |
|---|---|---|---|---|---|---|---|---|---|
| bible | bpe | per character | 49 | 0.215 | -0.115 | 0.503 | 0.155 | 43.000 | kor 4→47, ind 43→3, cmn 10→49 |
| bible | bpe | per whitespace word | 45 | 0.424 | 0.112 | 0.686 | 0.319 | 36.000 | quc 39→3, zul 8→41, kor 4→34 |
| bible | bpe | per UTF-8 byte | 49 | -0.206 | -0.458 | 0.088 | -0.141 | 45.000 | mya 49→4, tam 41→1, cmn 10→49 |
| bible | byte | per character | 34 | 0.188 | -0.209 | 0.547 | 0.141 | 31.000 | kor 1→32, ind 32→4, cmn 7→34 |
| bible | byte | per whitespace word | 30 | 0.391 | 0.020 | 0.695 | 0.264 | 21.000 | kor 1→22, tur 4→24, ind 29→11 |
| bible | byte | per UTF-8 byte | 34 | -0.434 | -0.646 | -0.147 | -0.291 | 30.000 | mya 34→4, tam 30→1, cmn 7→34 |


Between the alternative normalizations (Spearman rho): bpe: per character vs per whitespace word 0.569; bpe: per character vs per UTF-8 byte 0.261; bpe: per whitespace word vs per UTF-8 byte 0.019; byte: per character vs per whitespace word 0.451; byte: per character vs per UTF-8 byte -0.042; byte: per whitespace word vs per UTF-8 byte -0.227.


**Primary H1–H3 models refit on each normalization** (registered predictors, random effects and SESOI ±0.070 log2; H3 bootstrap 200 draws, fewer than registered)

| normalization | H1 estimate | H1 90% CI | H1 verdict | H2 estimate | H2 90% CI | H2 verdict | H3 min D_g | H3 min lower bound | H3 verdict |
|---|---|---|---|---|---|---|---|---|---|
| per verse (registered) | 0.092 | [0.007, 0.176] | inconclusive | 0.053 | [-0.022, 0.129] | inconclusive | -0.042 | -0.376 | inconclusive |
| per character | 0.209 | [0.005, 0.414] | inconclusive | 0.272 | [-0.043, 0.586] | inconclusive | 0.116 | -0.198 | inconclusive |
| per whitespace word | 0.256 | [-0.049, 0.560] | inconclusive | 0.355 | [0.054, 0.657] | inconclusive | -0.581 | -0.783 | refuted |
| per UTF-8 byte | 0.152 | [0.016, 0.288] | inconclusive | 0.014 | [-0.272, 0.301] | inconclusive | 0.647 | 0.298 | supported |


H1: SOV vs SVO, tokenizer A; H2: agglutinative vs fusional, tokenizer B; both adjusted for the writing block. H3: intersection–union test, D_g = writing block's adjusted R² gain minus block g's; the smallest D_g and the smallest one-sided 95% lower bound are shown. Under per byte the outcome subtracts log2 bytes per verse, which the log byte premium covariate largely absorbs.

### Bible arm vs synthetic arm (prereg section 2)

No synthetic-arm build yet: every verdict below is the Bible arm's alone and provisional.

Rule: prereg section 2: supported only if both arms agree in direction; disagreement reported as such.

| hypothesis | Bible | synthetic | Bible est. | synthetic est. | same sign | status | note |
|---|---|---|---|---|---|---|---|
| H1 | inconclusive | no result | +0.092 |  |  | **provisional (inconclusive, Bible arm only)** | synthetic arm: no build |
| H2 | inconclusive | no result | +0.053 |  |  | **provisional (inconclusive, Bible arm only)** | synthetic arm: no build |
| H3 | inconclusive | no result |  |  |  | **provisional (inconclusive, Bible arm only)** | synthetic arm: no build |
| H2b | supported | no result | +0.015 |  |  | **provisional (supported, Bible arm only)** | synthetic arm: no build |
| H4 | inconclusive | no result |  |  |  | **provisional (inconclusive, Bible arm only)** | synthetic arm: no build |
| H1b | | | | | | outside the replication | UN arm only (section 2: the UN scale counterfactual); not part of the synthetic replication |
