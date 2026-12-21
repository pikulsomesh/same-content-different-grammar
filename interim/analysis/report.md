# Analysis report

Results `build/interim/results_included` · language table `built from typology/data/features_coded.csv + data/bible/selection.csv` · 176 runs · arms: bible-ngram (52 languages, 28 counterfactual variants, 8 extra translations), bible-ngram-char (52 languages, 28 counterfactual variants, 8 extra translations)

Primary outcome: log2 of the total bits needed to encode each held-out verse at the final checkpoint (prereg section 4). A ranking orders languages by mean log2 bits per verse. Learning speed is the area under the mean-surprisal curve over the 20 checkpoints divided by the final surprisal.

## Decision gate (prereg section 6)

| check | question | value | threshold | passed | status |
|---|---|---|---|---|---|
| G1a | Bible rankings stable across seeds | n/a | 0.900 | n/a | incomplete: 0 of 6 seed pairs available |
| G1b | Rankings agree across tokenizers (reported, not a gate) | — | — | — | no data |
| G2 | UN rankings at 5 MB match rankings at 500 MB | n/a | 0.800 | n/a | incomplete: no un-5mb / un-500mb runs |
| G3 | Translation noise is small relative to language differences | n/a | 0.200 | n/a | no Bible runs |


**Outcome:** `incomplete`. The gate cannot be decided until every check has its inputs.

Writing-residualized gate values (reported, not gating; rankings replaced by residuals of the writing-system model): G1a n/a (log byte premium + script type + space separation); G2 n/a (no UN runs).

## Registered hypothesis tests (R, lme4 + lmerTest)

R version 4.3.3 (2024-02-29), lme4 1.1.35.1, lmerTest 3.1.3. SESOI ±0.07 log2 bits (about 5%). Verdicts: supported / refuted / inconclusive, as defined in prereg section 5.

| hypothesis | verdict |
|---|---|
| H1 | not run |
| H1b | not run |
| H2 | not run |
| H2b | not run |
| H3 | not run |
| H4 | not run |


### H1: word order

Not run: no Bible bpe data with SOV and SVO languages

### H1b: word order across UN data sizes

Not run: no UN English identity and verb-final/S-O-V-X runs

### H2: morphology

Not run: no Bible byte data with agglutinative and fusional languages

### H2b: Turkish fusionalized vs identity

Not run: no counterfactual runs

### H3: writing system

Not run: writing block or grammatical blocks missing from the language table

### H4: counterfactual speed

Not run: no counterfactual runs with an identity control

### Secondary: H1–H3 relative to the n-gram baseline

Outcome = log2 neural bits − log2 n-gram bits per verse. The character 5-gram (`y_ngram_char`) is the registered refit; the byte 5-gram (`y_ngram`) is reported but is not script-neutral.


### Coding sensitivity (prereg section 7)

| change | languages | H1 | H2 | H3 | coding_sensitive |
|---|---|---|---|---|---|
| family: alternative coding (hat, tpi) | hat, tpi | — | — | — |  |
| script_type: alternative coding (aii) | aii | — | — | — |  |
| case: alternative coding (mya) | mya | — | — | — |  |
| morphology: alternative coding (ben, ory, pes, hau, luo) | ben, ory, pes, hau, luo | — | — | — |  |


_R models took 0 s._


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


## Which verses are hard everywhere? — exploratory, not registered

Skipped: need >= 3 languages and >= 10 shared verses in bible/bpe.


## Figures (exploratory displays)

![figures/fig1_learning_curves.png](figures/fig1_learning_curves.png)


_Built in 4.9 s._


## Other cost normalizations — exploratory (not registered)

The registered outcome is log2 bits per held-out verse. Here each verse's bits are divided by its length in characters (code points), whitespace words or UTF-8 bytes before taking log2 and averaging over verses; the same languages, seeds, verses and models are used. Rank agreement is Spearman rho of seed-mean values against the registered per-verse ranking (95% interval: language bootstrap); Esperanto is left out as in H1–H3. Per word leaves out languages written without spaces.

Not run: no natural-language runs of arm bible
