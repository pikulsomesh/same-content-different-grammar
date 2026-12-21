# Interim analysis (provisional)

> **Provisional.** Conclusions here are interim looks at an incomplete study. No gate verdict, ranking or hypothesis result is final until every run of its arm is in (see *Arm completeness*). Interim looks do not change the registered plan: this page runs the frozen pipeline (`scripts/analyze.py`, `src/scdg/analysis/`) unchanged on the eligible runs.

Generated 2026-12-21 19:34 UTC by `scripts/interim.py` from `results/` at main `d34161a3ee`.

Pre-registration tag `prereg-v1`: `3c66f094a4`. Only runs trained from that commit or later are included (held-out test-book results exist only after the tag).

Runs found under results/: 176; included: **176**; left out: 0. Per-run list: [`runs_considered.csv`](runs_considered.csv).

## Arm completeness

| Group | Arm | Eligible runs | State |
|---|---|---|---|
| Bible, 50 languages | bible | 0 / 300 | not started |
| Bible extras (script controls) | bible | 0 / 12 | not started |
| Bible extra translations (G3) | bible-xt | 0 / 24 | not started |
| Bible counterfactual, English (H4) | bible-cf | 0 / 75 | not started |
| Bible counterfactual, Hindi | bible-cf | 0 / 50 | not started |
| Bible counterfactual, Turkish fusion (H2b) | bible-cf | 0 / 30 | not started |
| N-gram baseline, byte 5-gram | bible-ngram | 50 / 50 | complete |
| N-gram baseline, char 5-gram (registered refit) | bible-ngram-char | 50 / 50 | complete |
| Llama-style robustness (12 languages) | bible-llama | 0 / 12 | not started |
| UN 5 MB (G2) | un-5mb | 0 / 18 | not started |
| UN 50 MB | un-50mb | 0 / 18 | not started |
| UN 500 MB (G2), seed 0 | un-500mb | 0 / 6 | not started |
| UN H1b + positive control, 5/50 MB | un-5mb, un-50mb | 0 / 48 | not started |
| UN H1b + positive control, 500 MB seed 0 | un-500mb | 0 / 6 | not started |
| OpenSubtitles 5 MB / S_max (G2 secondary) | os-5mb, os-smax | 0 / 60 | not started |
| UN 500 MB seeds 1-2 (later) *(later)* | un-500mb | 0 / 22 | not started |

## Runs included

| Arm | Tokenizer | Runs | Languages | Language codes |
|---|---|---|---|---|
| bible-ngram | byte | 88 | 88 | aii, amh, arb, arb-latn, azj, ben, cmn, cmn__cmnfeb, deu, ell, eng, eng-cf-case, eng-cf-case_pron, eng-cf-consistent_head_final, eng-cf-gender_add, eng-cf-head_final, eng-cf-identity, eng-cf-postpositions, eng-cf-prodrop, eng-cf-relcl_pre, eng-cf-sov, eng-cf-sov_case, eng-cf-sov_case_pron, eng-cf-vso, eng-cf-vso_case, eng-cf-xov, eng__engwebp, epo, fin, fra, gug, hat, hau, heb, hin, hin-cf-gender_remove, hin-cf-head_initial, hin-cf-identity, hin-cf-ipa, hin-cf-prepositions, hin-cf-prodrop, hin-cf-relcl_post, hin-cf-romanize, hin-cf-svo, hin-cf-vso, hin__hin2017, hun, ibo, ind, ind__indags, ipk, jav, jpn, kor, luo, mal, mri, mya, ory, pes, plt, pol, por, quc, quy, rus, som, spa, spa__spaRV1909, swh, swh__swhulb, tam, tam__tam2017, tel, tgl, tha, tpi, tur, tur-cf-flexive, tur-cf-fusionalize, tur-cf-identity, uig, uig-latn, urd, vie, vie__vie1934, yor, zul |
| bible-ngram-char | byte | 88 | 88 | aii, amh, arb, arb-latn, azj, ben, cmn, cmn__cmnfeb, deu, ell, eng, eng-cf-case, eng-cf-case_pron, eng-cf-consistent_head_final, eng-cf-gender_add, eng-cf-head_final, eng-cf-identity, eng-cf-postpositions, eng-cf-prodrop, eng-cf-relcl_pre, eng-cf-sov, eng-cf-sov_case, eng-cf-sov_case_pron, eng-cf-vso, eng-cf-vso_case, eng-cf-xov, eng__engwebp, epo, fin, fra, gug, hat, hau, heb, hin, hin-cf-gender_remove, hin-cf-head_initial, hin-cf-identity, hin-cf-ipa, hin-cf-prepositions, hin-cf-prodrop, hin-cf-relcl_post, hin-cf-romanize, hin-cf-svo, hin-cf-vso, hin__hin2017, hun, ibo, ind, ind__indags, ipk, jav, jpn, kor, luo, mal, mri, mya, ory, pes, plt, pol, por, quc, quy, rus, som, spa, spa__spaRV1909, swh, swh__swhulb, tam, tam__tam2017, tel, tgl, tha, tpi, tur, tur-cf-flexive, tur-cf-fusionalize, tur-cf-identity, uig, uig-latn, urd, vie, vie__vie1934, yor, zul |

## Runs left out

_None: every run under results/ is in the analysis._

## Analysis of the included runs


Results `build/interim/results_included` · language table `built from typology/data/features_coded.csv + data/bible/selection.csv` · 176 runs · arms: bible-ngram (52 languages, 28 counterfactual variants, 8 extra translations), bible-ngram-char (52 languages, 28 counterfactual variants, 8 extra translations)

Primary outcome: log2 of the total bits needed to encode each held-out verse at the final checkpoint (prereg section 4). A ranking orders languages by mean log2 bits per verse. Learning speed is the area under the mean-surprisal curve over the 20 checkpoints divided by the final surprisal.

### Decision gate (prereg section 6)

| check | question | value | threshold | passed | status |
|---|---|---|---|---|---|
| G1a | Bible rankings stable across seeds | n/a | 0.900 | n/a | incomplete: 0 of 6 seed pairs available |
| G1b | Rankings agree across tokenizers (reported, not a gate) | — | — | — | no data |
| G2 | UN rankings at 5 MB match rankings at 500 MB | n/a | 0.800 | n/a | incomplete: no un-5mb / un-500mb runs |
| G3 | Translation noise is small relative to language differences | n/a | 0.200 | n/a | no Bible runs |


**Outcome:** `incomplete`. The gate cannot be decided until every check has its inputs.

Writing-residualized gate values (reported, not gating; rankings replaced by residuals of the writing-system model): G1a n/a (log byte premium + script type + space separation); G2 n/a (no UN runs).

### Registered hypothesis tests (R, lme4 + lmerTest)

R version 4.3.3 (2024-02-29), lme4 1.1.35.1, lmerTest 3.1.3. SESOI ±0.07 log2 bits (about 5%). Verdicts: supported / refuted / inconclusive, as defined in prereg section 5.

| hypothesis | verdict |
|---|---|
| H1 | not run |
| H1b | not run |
| H2 | not run |
| H2b | not run |
| H3 | not run |
| H4 | not run |


#### H1: word order

Not run: no Bible bpe data with SOV and SVO languages

#### H1b: word order across UN data sizes

Not run: no UN English identity and verb-final/S-O-V-X runs

#### H2: morphology

Not run: no Bible byte data with agglutinative and fusional languages

#### H2b: Turkish fusionalized vs identity

Not run: no counterfactual runs

#### H3: writing system

Not run: writing block or grammatical blocks missing from the language table

#### H4: counterfactual speed

Not run: no counterfactual runs with an identity control

#### Secondary: H1–H3 relative to the n-gram baseline

Outcome = log2 neural bits − log2 n-gram bits per verse. The character 5-gram (`y_ngram_char`) is the registered refit; the byte 5-gram (`y_ngram`) is reported but is not script-neutral.


#### Coding sensitivity (prereg section 7)

| change | languages | H1 | H2 | H3 | coding_sensitive |
|---|---|---|---|---|---|
| family: alternative coding (hat, tpi) | hat, tpi | — | — | — |  |
| script_type: alternative coding (aii) | aii | — | — | — |  |
| case: alternative coding (mya) | mya | — | — | — |  |
| morphology: alternative coding (ben, ory, pes, hau, luo) | ben, ory, pes, hau, luo | — | — | — |  |


_R models took 0 s._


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


### Which verses are hard everywhere? — exploratory, not registered

Skipped: need >= 3 languages and >= 10 shared verses in bible/bpe.


### Figures (exploratory displays)

![figures/fig1_learning_curves.png](analysis/figures/fig1_learning_curves.png)


_Built in 5.7 s._


### Other cost normalizations — exploratory (not registered)

The registered outcome is log2 bits per held-out verse. Here each verse's bits are divided by its length in characters (code points), whitespace words or UTF-8 bytes before taking log2 and averaging over verses; the same languages, seeds, verses and models are used. Rank agreement is Spearman rho of seed-mean values against the registered per-verse ranking (95% interval: language bootstrap); Esperanto is left out as in H1–H3. Per word leaves out languages written without spaces.

Not run: no natural-language runs of arm bible
