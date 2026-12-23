# Run progress

Generated 2026-12-23 17:13 UTC by `scripts/progress.py` from `configs/expected_runs.yaml` and `results/` on main. Running and failed states come from Train matrix jobs of the last 14 days.

Legend: ✅ done (verse_bits.tsv committed) · 📦 job succeeded, results not committed yet · 🔄 running or queued · ❌ last job failed · ⚠️ partial results committed (job died) · `·` not started

**Required runs: 505 of 761 done (66%)**, 2 finished awaiting commit, 211 running, 36 failed, 7 not started.

| Group | Arm | Tokenizers | Seeds | Expected | Done | Awaiting commit | Running | Failed | Missing | Done % |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Bible, 50 languages](#bible-50-languages) | bible | bpe, byte | 0,1,2 | 300 | 238 | 1 | 61 | 0 | 0 | 79% |
| [Bible extras (script controls)](#bible-extras-script-controls) | bible | bpe, byte | 0,1,2 | 12 | 6 | 0 | 6 | 0 | 0 | 50% |
| [Bible extra translations (G3)](#bible-extra-translations-g3) | bible-xt | bpe | 0,1,2 | 24 | 24 | 0 | 0 | 0 | 0 | 100% |
| [Bible counterfactual, English (H4)](#bible-counterfactual-english-h4) | bible-cf | bpe | 0,1,2,3,4 | 75 | 51 | 0 | 24 | 0 | 0 | 68% |
| [Bible counterfactual, Hindi](#bible-counterfactual-hindi) | bible-cf | bpe | 0,1,2,3,4 | 50 | 0 | 0 | 50 | 0 | 0 | 0% |
| [Bible counterfactual, Turkish fusion (H2b)](#bible-counterfactual-turkish-fusion-h2b) | bible-cf | bpe, byte | 0,1,2,3,4 | 30 | 25 | 0 | 0 | 0 | 5 | 83% |
| [Synthetic, 50 languages (G3 failed; confirmatory replication of H1-H3)](#synthetic-50-languages-g3-failed-confirmatory-replication-of-h1-h3) *(later)* | synth | bpe, byte | 0,1,2 | 300 | 0 | 0 | 0 | 0 | 300 | 0% |
| [Synthetic counterfactual, English (H4 replication)](#synthetic-counterfactual-english-h4-replication) *(later)* | synth-cf | bpe | 0,1,2,3,4 | 75 | 0 | 0 | 0 | 0 | 75 | 0% |
| [Synthetic counterfactual, Hindi (H4 replication)](#synthetic-counterfactual-hindi-h4-replication) *(later)* | synth-cf | bpe | 0,1,2,3,4 | 50 | 0 | 0 | 0 | 0 | 50 | 0% |
| [Synthetic counterfactual, Turkish fusion (H2b replication)](#synthetic-counterfactual-turkish-fusion-h2b-replication) *(later)* | synth-cf | bpe, byte | 0,1,2,3,4 | 30 | 0 | 0 | 0 | 0 | 30 | 0% |
| [N-gram baseline, byte 5-gram](#n-gram-baseline-byte-5-gram) | bible-ngram | byte | 0 | 50 | 50 | 0 | 0 | 0 | 0 | 100% |
| [N-gram baseline, char 5-gram (registered refit)](#n-gram-baseline-char-5-gram-registered-refit) | bible-ngram-char | byte | 0 | 50 | 50 | 0 | 0 | 0 | 0 | 100% |
| [Llama-style robustness (12 languages)](#llama-style-robustness-12-languages) | bible-llama | bpe | 0 | 12 | 12 | 0 | 0 | 0 | 0 | 100% |
| [UN 5 MB (G2)](#un-5-mb-g2) | un-5mb | bpe | 0,1,2 | 18 | 14 | 0 | 4 | 0 | 0 | 78% |
| [UN 50 MB](#un-50-mb) | un-50mb | bpe | 0,1,2 | 18 | 0 | 0 | 2 | 16 | 0 | 0% |
| [UN 500 MB (G2), seed 0](#un-500-mb-g2-seed-0) | un-500mb | bpe | 0 | 6 | 0 | 0 | 5 | 1 | 0 | 0% |
| [UN H1b + positive control, 5/50 MB](#un-h1b--positive-control-550-mb) | un-5mb, un-50mb | bpe | 0,1,2 | 48 | 0 | 0 | 31 | 17 | 0 | 0% |
| [UN H1b + positive control, 500 MB seed 0](#un-h1b--positive-control-500-mb-seed-0) | un-500mb | bpe | 0 | 6 | 0 | 0 | 4 | 2 | 0 | 0% |
| [OpenSubtitles 5 MB / S_max (G2 secondary)](#opensubtitles-5-mb--s_max-g2-secondary) | os-5mb, os-smax | bpe | 0,1,2 | 60 | 33 | 1 | 24 | 0 | 2 | 55% |
| [UN 500 MB seeds 1-2 (later)](#un-500-mb-seeds-1-2-later) *(later)* | un-500mb | bpe | 1,2 | 22 | 0 | 0 | 0 | 0 | 22 | 0% |
| [Capacity arm, ~40M at UN 50 MB (secondary, Mac Mini)](#capacity-arm-40m-at-un-50-mb-secondary-mac-mini) | un-50mb-40m | bpe | 0 | 2 | 2 | 0 | 0 | 0 | 0 | 100% |

## Failed runs

Re-dispatch the Train matrix workflow for these (it skips finished runs).

- `un-500mb/cmn/bpe/seed0`
- `un-500mb/eng-cf-identity/bpe/seed0`
- `un-500mb/eng-cf-xov/bpe/seed0`
- `un-50mb/arb/bpe/seed0`
- `un-50mb/arb/bpe/seed1`
- `un-50mb/arb/bpe/seed2`
- `un-50mb/cmn/bpe/seed0`
- `un-50mb/cmn/bpe/seed1`
- `un-50mb/cmn/bpe/seed2`
- `un-50mb/eng/bpe/seed0`
- `un-50mb/eng/bpe/seed1`
- `un-50mb/eng/bpe/seed2`
- `un-50mb/eng-cf-identity/bpe/seed0`
- `un-50mb/eng-cf-identity/bpe/seed1`
- `un-50mb/eng-cf-identity/bpe/seed2`
- `un-50mb/eng-cf-localshuffle/bpe/seed0`
- `un-50mb/eng-cf-localshuffle/bpe/seed1`
- `un-50mb/eng-cf-localshuffle/bpe/seed2`
- `un-50mb/eng-cf-localshuffle_p10/bpe/seed1`
- `un-50mb/eng-cf-localshuffle_p10/bpe/seed2`
- `un-50mb/eng-cf-localshuffle_p25/bpe/seed1`
- `un-50mb/eng-cf-localshuffle_p25/bpe/seed2`
- `un-50mb/eng-cf-parsenoise/bpe/seed1`
- `un-50mb/eng-cf-parsenoise/bpe/seed2`
- `un-50mb/eng-cf-sov/bpe/seed0`
- `un-50mb/eng-cf-sov/bpe/seed1`
- `un-50mb/eng-cf-xov/bpe/seed0`
- `un-50mb/eng-cf-xov/bpe/seed1`
- `un-50mb/eng-cf-xov/bpe/seed2`
- `un-50mb/fra/bpe/seed0`
- `un-50mb/fra/bpe/seed1`
- `un-50mb/fra/bpe/seed2`
- `un-50mb/rus/bpe/seed1`
- `un-50mb/rus/bpe/seed2`
- `un-50mb/spa/bpe/seed1`
- `un-50mb/spa/bpe/seed2`

## Bible, 50 languages

| Language | bpe s0 | bpe s1 | bpe s2 | byte s0 | byte s1 | byte s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| eng | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| deu | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| spa | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| por | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| fra | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| rus | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| pol | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| ell | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| hin | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| urd | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| ben | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| ory | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| pes | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| tam | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| tel | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| mal | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| tur | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| azj | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| uig | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| fin | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| hun | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| jpn | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| kor | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| cmn | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| mya | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| tha | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| vie | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| ind | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| jav | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| tgl | ✅ | ✅ | ✅ | ✅ | 📦 | 🔄 | 4/6 |
| plt | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| mri | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| arb | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| heb | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| amh | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| aii | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| som | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| hau | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| swh | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| zul | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| yor | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| ibo | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| quy | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| gug | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| hat | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| tpi | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| quc | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| luo | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| ipk | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| epo | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |

## Bible extras (script controls)

| Language | bpe s0 | bpe s1 | bpe s2 | byte s0 | byte s1 | byte s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| uig-latn | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| arb-latn | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |

## Bible extra translations (G3)

| Language | bpe s0 | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | :-: | ---: |
| eng__engwebp | ✅ | ✅ | ✅ | 3/3 |
| spa__spaRV1909 | ✅ | ✅ | ✅ | 3/3 |
| hin__hin2017 | ✅ | ✅ | ✅ | 3/3 |
| tam__tam2017 | ✅ | ✅ | ✅ | 3/3 |
| vie__vie1934 | ✅ | ✅ | ✅ | 3/3 |
| swh__swhulb | ✅ | ✅ | ✅ | 3/3 |
| cmn__cmnfeb | ✅ | ✅ | ✅ | 3/3 |
| ind__indags | ✅ | ✅ | ✅ | 3/3 |

## Bible counterfactual, English (H4)

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | ---: |
| eng-cf-identity | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-sov | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-vso | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-postpositions | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-relcl_pre | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-head_final | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-gender_add | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-case | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-case_pron | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-sov_case_pron | ✅ | ✅ | ✅ | ✅ | ✅ | 5/5 |
| eng-cf-sov_case | ✅ | 🔄 | 🔄 | 🔄 | 🔄 | 1/5 |
| eng-cf-vso_case | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| eng-cf-prodrop | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| eng-cf-consistent_head_final | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| eng-cf-xov | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |

## Bible counterfactual, Hindi

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | ---: |
| hin-cf-identity | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-svo | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-vso | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-prepositions | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-relcl_post | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-head_initial | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-gender_remove | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-prodrop | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-romanize | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |
| hin-cf-ipa | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/5 |

## Bible counterfactual, Turkish fusion (H2b)

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | byte s0 | byte s1 | byte s2 | byte s3 | byte s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| tur-cf-identity | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 10/10 |
| tur-cf-fusionalize | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 10/10 |
| tur-cf-flexive | ✅ | ✅ | ✅ | ✅ | ✅ | · | · | · | · | · | 5/10 |

## Synthetic, 50 languages (G3 failed; confirmatory replication of H1-H3)

| Language | bpe s0 | bpe s1 | bpe s2 | byte s0 | byte s1 | byte s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| eng | · | · | · | · | · | · | 0/6 |
| deu | · | · | · | · | · | · | 0/6 |
| spa | · | · | · | · | · | · | 0/6 |
| por | · | · | · | · | · | · | 0/6 |
| fra | · | · | · | · | · | · | 0/6 |
| rus | · | · | · | · | · | · | 0/6 |
| pol | · | · | · | · | · | · | 0/6 |
| ell | · | · | · | · | · | · | 0/6 |
| hin | · | · | · | · | · | · | 0/6 |
| urd | · | · | · | · | · | · | 0/6 |
| ben | · | · | · | · | · | · | 0/6 |
| ory | · | · | · | · | · | · | 0/6 |
| pes | · | · | · | · | · | · | 0/6 |
| tam | · | · | · | · | · | · | 0/6 |
| tel | · | · | · | · | · | · | 0/6 |
| mal | · | · | · | · | · | · | 0/6 |
| tur | · | · | · | · | · | · | 0/6 |
| azj | · | · | · | · | · | · | 0/6 |
| uig | · | · | · | · | · | · | 0/6 |
| fin | · | · | · | · | · | · | 0/6 |
| hun | · | · | · | · | · | · | 0/6 |
| jpn | · | · | · | · | · | · | 0/6 |
| kor | · | · | · | · | · | · | 0/6 |
| cmn | · | · | · | · | · | · | 0/6 |
| mya | · | · | · | · | · | · | 0/6 |
| tha | · | · | · | · | · | · | 0/6 |
| vie | · | · | · | · | · | · | 0/6 |
| ind | · | · | · | · | · | · | 0/6 |
| jav | · | · | · | · | · | · | 0/6 |
| tgl | · | · | · | · | · | · | 0/6 |
| plt | · | · | · | · | · | · | 0/6 |
| mri | · | · | · | · | · | · | 0/6 |
| arb | · | · | · | · | · | · | 0/6 |
| heb | · | · | · | · | · | · | 0/6 |
| amh | · | · | · | · | · | · | 0/6 |
| aii | · | · | · | · | · | · | 0/6 |
| som | · | · | · | · | · | · | 0/6 |
| hau | · | · | · | · | · | · | 0/6 |
| swh | · | · | · | · | · | · | 0/6 |
| zul | · | · | · | · | · | · | 0/6 |
| yor | · | · | · | · | · | · | 0/6 |
| ibo | · | · | · | · | · | · | 0/6 |
| quy | · | · | · | · | · | · | 0/6 |
| gug | · | · | · | · | · | · | 0/6 |
| hat | · | · | · | · | · | · | 0/6 |
| tpi | · | · | · | · | · | · | 0/6 |
| quc | · | · | · | · | · | · | 0/6 |
| luo | · | · | · | · | · | · | 0/6 |
| ipk | · | · | · | · | · | · | 0/6 |
| epo | · | · | · | · | · | · | 0/6 |

## Synthetic counterfactual, English (H4 replication)

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | ---: |
| eng-cf-identity | · | · | · | · | · | 0/5 |
| eng-cf-sov | · | · | · | · | · | 0/5 |
| eng-cf-vso | · | · | · | · | · | 0/5 |
| eng-cf-postpositions | · | · | · | · | · | 0/5 |
| eng-cf-relcl_pre | · | · | · | · | · | 0/5 |
| eng-cf-head_final | · | · | · | · | · | 0/5 |
| eng-cf-gender_add | · | · | · | · | · | 0/5 |
| eng-cf-case | · | · | · | · | · | 0/5 |
| eng-cf-case_pron | · | · | · | · | · | 0/5 |
| eng-cf-sov_case_pron | · | · | · | · | · | 0/5 |
| eng-cf-sov_case | · | · | · | · | · | 0/5 |
| eng-cf-vso_case | · | · | · | · | · | 0/5 |
| eng-cf-prodrop | · | · | · | · | · | 0/5 |
| eng-cf-consistent_head_final | · | · | · | · | · | 0/5 |
| eng-cf-xov | · | · | · | · | · | 0/5 |

## Synthetic counterfactual, Hindi (H4 replication)

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | ---: |
| hin-cf-identity | · | · | · | · | · | 0/5 |
| hin-cf-svo | · | · | · | · | · | 0/5 |
| hin-cf-vso | · | · | · | · | · | 0/5 |
| hin-cf-prepositions | · | · | · | · | · | 0/5 |
| hin-cf-relcl_post | · | · | · | · | · | 0/5 |
| hin-cf-head_initial | · | · | · | · | · | 0/5 |
| hin-cf-gender_remove | · | · | · | · | · | 0/5 |
| hin-cf-prodrop | · | · | · | · | · | 0/5 |
| hin-cf-romanize | · | · | · | · | · | 0/5 |
| hin-cf-ipa | · | · | · | · | · | 0/5 |

## Synthetic counterfactual, Turkish fusion (H2b replication)

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | byte s0 | byte s1 | byte s2 | byte s3 | byte s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| tur-cf-identity | · | · | · | · | · | · | · | · | · | · | 0/10 |
| tur-cf-fusionalize | · | · | · | · | · | · | · | · | · | · | 0/10 |
| tur-cf-flexive | · | · | · | · | · | · | · | · | · | · | 0/10 |

## N-gram baseline, byte 5-gram

| Language | byte s0 | Done |
| --- | :-: | ---: |
| eng | ✅ | 1/1 |
| deu | ✅ | 1/1 |
| spa | ✅ | 1/1 |
| por | ✅ | 1/1 |
| fra | ✅ | 1/1 |
| rus | ✅ | 1/1 |
| pol | ✅ | 1/1 |
| ell | ✅ | 1/1 |
| hin | ✅ | 1/1 |
| urd | ✅ | 1/1 |
| ben | ✅ | 1/1 |
| ory | ✅ | 1/1 |
| pes | ✅ | 1/1 |
| tam | ✅ | 1/1 |
| tel | ✅ | 1/1 |
| mal | ✅ | 1/1 |
| tur | ✅ | 1/1 |
| azj | ✅ | 1/1 |
| uig | ✅ | 1/1 |
| fin | ✅ | 1/1 |
| hun | ✅ | 1/1 |
| jpn | ✅ | 1/1 |
| kor | ✅ | 1/1 |
| cmn | ✅ | 1/1 |
| mya | ✅ | 1/1 |
| tha | ✅ | 1/1 |
| vie | ✅ | 1/1 |
| ind | ✅ | 1/1 |
| jav | ✅ | 1/1 |
| tgl | ✅ | 1/1 |
| plt | ✅ | 1/1 |
| mri | ✅ | 1/1 |
| arb | ✅ | 1/1 |
| heb | ✅ | 1/1 |
| amh | ✅ | 1/1 |
| aii | ✅ | 1/1 |
| som | ✅ | 1/1 |
| hau | ✅ | 1/1 |
| swh | ✅ | 1/1 |
| zul | ✅ | 1/1 |
| yor | ✅ | 1/1 |
| ibo | ✅ | 1/1 |
| quy | ✅ | 1/1 |
| gug | ✅ | 1/1 |
| hat | ✅ | 1/1 |
| tpi | ✅ | 1/1 |
| quc | ✅ | 1/1 |
| luo | ✅ | 1/1 |
| ipk | ✅ | 1/1 |
| epo | ✅ | 1/1 |

## N-gram baseline, char 5-gram (registered refit)

| Language | byte s0 | Done |
| --- | :-: | ---: |
| eng | ✅ | 1/1 |
| deu | ✅ | 1/1 |
| spa | ✅ | 1/1 |
| por | ✅ | 1/1 |
| fra | ✅ | 1/1 |
| rus | ✅ | 1/1 |
| pol | ✅ | 1/1 |
| ell | ✅ | 1/1 |
| hin | ✅ | 1/1 |
| urd | ✅ | 1/1 |
| ben | ✅ | 1/1 |
| ory | ✅ | 1/1 |
| pes | ✅ | 1/1 |
| tam | ✅ | 1/1 |
| tel | ✅ | 1/1 |
| mal | ✅ | 1/1 |
| tur | ✅ | 1/1 |
| azj | ✅ | 1/1 |
| uig | ✅ | 1/1 |
| fin | ✅ | 1/1 |
| hun | ✅ | 1/1 |
| jpn | ✅ | 1/1 |
| kor | ✅ | 1/1 |
| cmn | ✅ | 1/1 |
| mya | ✅ | 1/1 |
| tha | ✅ | 1/1 |
| vie | ✅ | 1/1 |
| ind | ✅ | 1/1 |
| jav | ✅ | 1/1 |
| tgl | ✅ | 1/1 |
| plt | ✅ | 1/1 |
| mri | ✅ | 1/1 |
| arb | ✅ | 1/1 |
| heb | ✅ | 1/1 |
| amh | ✅ | 1/1 |
| aii | ✅ | 1/1 |
| som | ✅ | 1/1 |
| hau | ✅ | 1/1 |
| swh | ✅ | 1/1 |
| zul | ✅ | 1/1 |
| yor | ✅ | 1/1 |
| ibo | ✅ | 1/1 |
| quy | ✅ | 1/1 |
| gug | ✅ | 1/1 |
| hat | ✅ | 1/1 |
| tpi | ✅ | 1/1 |
| quc | ✅ | 1/1 |
| luo | ✅ | 1/1 |
| ipk | ✅ | 1/1 |
| epo | ✅ | 1/1 |

## Llama-style robustness (12 languages)

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| eng | ✅ | 1/1 |
| rus | ✅ | 1/1 |
| hin | ✅ | 1/1 |
| tur | ✅ | 1/1 |
| fin | ✅ | 1/1 |
| jpn | ✅ | 1/1 |
| cmn | ✅ | 1/1 |
| tha | ✅ | 1/1 |
| tam | ✅ | 1/1 |
| arb | ✅ | 1/1 |
| swh | ✅ | 1/1 |
| tgl | ✅ | 1/1 |

## UN 5 MB (G2)

| Language | bpe s0 | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | :-: | ---: |
| arb | ✅ | ✅ | ✅ | 3/3 |
| cmn | ✅ | ✅ | ✅ | 3/3 |
| eng | ✅ | ✅ | ✅ | 3/3 |
| fra | ✅ | ✅ | ✅ | 3/3 |
| rus | ✅ | ✅ | 🔄 | 2/3 |
| spa | 🔄 | 🔄 | 🔄 | 0/3 |

## UN 50 MB

| Language | bpe s0 | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | :-: | ---: |
| arb | ❌ | ❌ | ❌ | 0/3 |
| cmn | ❌ | ❌ | ❌ | 0/3 |
| eng | ❌ | ❌ | ❌ | 0/3 |
| fra | ❌ | ❌ | ❌ | 0/3 |
| rus | 🔄 | ❌ | ❌ | 0/3 |
| spa | 🔄 | ❌ | ❌ | 0/3 |

## UN 500 MB (G2), seed 0

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| arb | 🔄 | 0/1 |
| cmn | ❌ | 0/1 |
| eng | 🔄 | 0/1 |
| fra | 🔄 | 0/1 |
| rus | 🔄 | 0/1 |
| spa | 🔄 | 0/1 |

## UN H1b + positive control, 5/50 MB

| Language | un-5mb bpe s0 | un-5mb bpe s1 | un-5mb bpe s2 | un-50mb bpe s0 | un-50mb bpe s1 | un-50mb bpe s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| eng-cf-identity | 🔄 | 🔄 | 🔄 | ❌ | ❌ | ❌ | 0/6 |
| eng-cf-xov | 🔄 | 🔄 | 🔄 | ❌ | ❌ | ❌ | 0/6 |
| eng-cf-sov | 🔄 | 🔄 | 🔄 | ❌ | ❌ | 🔄 | 0/6 |
| eng-cf-consistent_head_final | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 🔄 | 0/6 |
| eng-cf-localshuffle | 🔄 | 🔄 | 🔄 | ❌ | ❌ | ❌ | 0/6 |
| eng-cf-localshuffle_p25 | 🔄 | 🔄 | 🔄 | 🔄 | ❌ | ❌ | 0/6 |
| eng-cf-localshuffle_p10 | 🔄 | 🔄 | 🔄 | 🔄 | ❌ | ❌ | 0/6 |
| eng-cf-parsenoise | 🔄 | 🔄 | 🔄 | 🔄 | ❌ | ❌ | 0/6 |

## UN H1b + positive control, 500 MB seed 0

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| eng-cf-identity | ❌ | 0/1 |
| eng-cf-xov | ❌ | 0/1 |
| eng-cf-sov | 🔄 | 0/1 |
| eng-cf-consistent_head_final | 🔄 | 0/1 |
| eng-cf-localshuffle | 🔄 | 0/1 |
| eng-cf-localshuffle_p25 | 🔄 | 0/1 |

## OpenSubtitles 5 MB / S_max (G2 secondary)

| Language | os-5mb bpe s0 | os-5mb bpe s1 | os-5mb bpe s2 | os-smax bpe s0 | os-smax bpe s1 | os-smax bpe s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| arb | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 6/6 |
| cmn | ✅ | ✅ | ✅ | ✅ | ✅ | 📦 | 5/6 |
| eng | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| fra | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| rus | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| spa | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| tur | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| pes | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| hun | ✅ | ✅ | ✅ | 🔄 | 🔄 | 🔄 | 3/6 |
| fin | ✅ | · | · | 🔄 | 🔄 | 🔄 | 1/6 |

## UN 500 MB seeds 1-2 (later)

| Language | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | ---: |
| arb | · | · | 0/2 |
| cmn | · | · | 0/2 |
| eng | · | · | 0/2 |
| fra | · | · | 0/2 |
| rus | · | · | 0/2 |
| spa | · | · | 0/2 |
| eng-cf-identity | · | · | 0/2 |
| eng-cf-xov | · | · | 0/2 |
| eng-cf-sov | · | · | 0/2 |
| eng-cf-consistent_head_final | · | · | 0/2 |
| eng-cf-localshuffle | · | · | 0/2 |

## Capacity arm, ~40M at UN 50 MB (secondary, Mac Mini)

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| eng-cf-identity | ✅ | 1/1 |
| eng-cf-xov | ✅ | 1/1 |

## Other runs (not in configs/expected_runs.yaml)

| Arm | Language | Tokenizer | Seed | Status |
| --- | --- | --- | ---: | :-: |
| bible-cf | eng-cf-parsenoise | bpe | 0 | ✅ |
| bible-cf | eng-cf-parsenoise | bpe | 1 | ✅ |
| bible-cf | eng-cf-parsenoise | bpe | 2 | ✅ |
| bible-cf | eng-cf-parsenoise | bpe | 3 | ✅ |
| bible-cf | eng-cf-parsenoise | bpe | 4 | ✅ |
| bible-ngram | arb-latn | byte | 0 | ✅ |
| bible-ngram | cmn__cmnfeb | byte | 0 | ✅ |
| bible-ngram | eng-cf-case | byte | 0 | ✅ |
| bible-ngram | eng-cf-case_pron | byte | 0 | ✅ |
| bible-ngram | eng-cf-consistent_head_final | byte | 0 | ✅ |
| bible-ngram | eng-cf-gender_add | byte | 0 | ✅ |
| bible-ngram | eng-cf-head_final | byte | 0 | ✅ |
| bible-ngram | eng-cf-identity | byte | 0 | ✅ |
| bible-ngram | eng-cf-postpositions | byte | 0 | ✅ |
| bible-ngram | eng-cf-prodrop | byte | 0 | ✅ |
| bible-ngram | eng-cf-relcl_pre | byte | 0 | ✅ |
| bible-ngram | eng-cf-sov | byte | 0 | ✅ |
| bible-ngram | eng-cf-sov_case | byte | 0 | ✅ |
| bible-ngram | eng-cf-sov_case_pron | byte | 0 | ✅ |
| bible-ngram | eng-cf-vso | byte | 0 | ✅ |
| bible-ngram | eng-cf-vso_case | byte | 0 | ✅ |
| bible-ngram | eng-cf-xov | byte | 0 | ✅ |
| bible-ngram | eng__engwebp | byte | 0 | ✅ |
| bible-ngram | hin-cf-gender_remove | byte | 0 | ✅ |
| bible-ngram | hin-cf-head_initial | byte | 0 | ✅ |
| bible-ngram | hin-cf-identity | byte | 0 | ✅ |
| bible-ngram | hin-cf-ipa | byte | 0 | ✅ |
| bible-ngram | hin-cf-prepositions | byte | 0 | ✅ |
| bible-ngram | hin-cf-prodrop | byte | 0 | ✅ |
| bible-ngram | hin-cf-relcl_post | byte | 0 | ✅ |
| bible-ngram | hin-cf-romanize | byte | 0 | ✅ |
| bible-ngram | hin-cf-svo | byte | 0 | ✅ |
| bible-ngram | hin-cf-vso | byte | 0 | ✅ |
| bible-ngram | hin__hin2017 | byte | 0 | ✅ |
| bible-ngram | ind__indags | byte | 0 | ✅ |
| bible-ngram | spa__spaRV1909 | byte | 0 | ✅ |
| bible-ngram | swh__swhulb | byte | 0 | ✅ |
| bible-ngram | tam__tam2017 | byte | 0 | ✅ |
| bible-ngram | tur-cf-flexive | byte | 0 | ✅ |
| bible-ngram | tur-cf-fusionalize | byte | 0 | ✅ |
| bible-ngram | tur-cf-identity | byte | 0 | ✅ |
| bible-ngram | uig-latn | byte | 0 | ✅ |
| bible-ngram | vie__vie1934 | byte | 0 | ✅ |
| bible-ngram-char | arb-latn | byte | 0 | ✅ |
| bible-ngram-char | cmn__cmnfeb | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-case | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-case_pron | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-consistent_head_final | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-gender_add | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-head_final | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-identity | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-postpositions | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-prodrop | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-relcl_pre | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-sov | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-sov_case | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-sov_case_pron | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-vso | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-vso_case | byte | 0 | ✅ |
| bible-ngram-char | eng-cf-xov | byte | 0 | ✅ |
| bible-ngram-char | eng__engwebp | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-gender_remove | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-head_initial | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-identity | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-ipa | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-prepositions | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-prodrop | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-relcl_post | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-romanize | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-svo | byte | 0 | ✅ |
| bible-ngram-char | hin-cf-vso | byte | 0 | ✅ |
| bible-ngram-char | hin__hin2017 | byte | 0 | ✅ |
| bible-ngram-char | ind__indags | byte | 0 | ✅ |
| bible-ngram-char | spa__spaRV1909 | byte | 0 | ✅ |
| bible-ngram-char | swh__swhulb | byte | 0 | ✅ |
| bible-ngram-char | tam__tam2017 | byte | 0 | ✅ |
| bible-ngram-char | tur-cf-flexive | byte | 0 | ✅ |
| bible-ngram-char | tur-cf-fusionalize | byte | 0 | ✅ |
| bible-ngram-char | tur-cf-identity | byte | 0 | ✅ |
| bible-ngram-char | uig-latn | byte | 0 | ✅ |
| bible-ngram-char | vie__vie1934 | byte | 0 | ✅ |

