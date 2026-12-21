# Run progress

Generated 2026-12-21 07:21 UTC by `scripts/progress.py` from `configs/expected_runs.yaml` and `results/` on main. Running and failed states come from Train matrix jobs of the last 14 days.

Legend: ✅ done (verse_bits.tsv committed) · 📦 job succeeded, results not committed yet · 🔄 running or queued · ❌ last job failed · ⚠️ partial results committed (job died) · `·` not started

**Required runs: 0 of 759 done (0%)**, 0 finished awaiting commit, 0 running, 0 failed, 759 not started.

| Group | Arm | Tokenizers | Seeds | Expected | Done | Awaiting commit | Running | Failed | Missing | Done % |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Bible, 50 languages](#bible-50-languages) | bible | bpe, byte | 0,1,2 | 300 | 0 | 0 | 0 | 0 | 300 | 0% |
| [Bible extras (script controls)](#bible-extras-script-controls) | bible | bpe, byte | 0,1,2 | 12 | 0 | 0 | 0 | 0 | 12 | 0% |
| [Bible extra translations (G3)](#bible-extra-translations-g3) | bible-xt | bpe | 0,1,2 | 24 | 0 | 0 | 0 | 0 | 24 | 0% |
| [Bible counterfactual, English (H4)](#bible-counterfactual-english-h4) | bible-cf | bpe | 0,1,2,3,4 | 75 | 0 | 0 | 0 | 0 | 75 | 0% |
| [Bible counterfactual, Hindi](#bible-counterfactual-hindi) | bible-cf | bpe | 0,1,2,3,4 | 50 | 0 | 0 | 0 | 0 | 50 | 0% |
| [Bible counterfactual, Turkish fusion (H2b)](#bible-counterfactual-turkish-fusion-h2b) | bible-cf | bpe, byte | 0,1,2,3,4 | 30 | 0 | 0 | 0 | 0 | 30 | 0% |
| [N-gram baseline, byte 5-gram](#n-gram-baseline-byte-5-gram) | bible-ngram | byte | 0 | 50 | 0 | 0 | 0 | 0 | 50 | 0% |
| [N-gram baseline, char 5-gram (registered refit)](#n-gram-baseline-char-5-gram-registered-refit) | bible-ngram-char | byte | 0 | 50 | 0 | 0 | 0 | 0 | 50 | 0% |
| [Llama-style robustness (12 languages)](#llama-style-robustness-12-languages) | bible-llama | bpe | 0 | 12 | 0 | 0 | 0 | 0 | 12 | 0% |
| [UN 5 MB (G2)](#un-5-mb-g2) | un-5mb | bpe | 0,1,2 | 18 | 0 | 0 | 0 | 0 | 18 | 0% |
| [UN 50 MB](#un-50-mb) | un-50mb | bpe | 0,1,2 | 18 | 0 | 0 | 0 | 0 | 18 | 0% |
| [UN 500 MB (G2), seed 0](#un-500-mb-g2-seed-0) | un-500mb | bpe | 0 | 6 | 0 | 0 | 0 | 0 | 6 | 0% |
| [UN H1b + positive control, 5/50 MB](#un-h1b--positive-control-550-mb) | un-5mb, un-50mb | bpe | 0,1,2 | 48 | 0 | 0 | 0 | 0 | 48 | 0% |
| [UN H1b + positive control, 500 MB seed 0](#un-h1b--positive-control-500-mb-seed-0) | un-500mb | bpe | 0 | 6 | 0 | 0 | 0 | 0 | 6 | 0% |
| [OpenSubtitles 5 MB / S_max (G2 secondary)](#opensubtitles-5-mb--s_max-g2-secondary) | os-5mb, os-smax | bpe | 0,1,2 | 60 | 0 | 0 | 0 | 0 | 60 | 0% |
| [UN 500 MB seeds 1-2 (later)](#un-500-mb-seeds-1-2-later) *(later)* | un-500mb | bpe | 1,2 | 22 | 0 | 0 | 0 | 0 | 22 | 0% |

## Bible, 50 languages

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

## Bible extras (script controls)

| Language | bpe s0 | bpe s1 | bpe s2 | byte s0 | byte s1 | byte s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| uig-latn | · | · | · | · | · | · | 0/6 |
| arb-latn | · | · | · | · | · | · | 0/6 |

## Bible extra translations (G3)

| Language | bpe s0 | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | :-: | ---: |
| eng__engwebp | · | · | · | 0/3 |
| spa__spaRV1909 | · | · | · | 0/3 |
| hin__hin2017 | · | · | · | 0/3 |
| tam__tam2017 | · | · | · | 0/3 |
| vie__vie1934 | · | · | · | 0/3 |
| swh__swhulb | · | · | · | 0/3 |
| cmn__cmnfeb | · | · | · | 0/3 |
| ind__indags | · | · | · | 0/3 |

## Bible counterfactual, English (H4)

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

## Bible counterfactual, Hindi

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

## Bible counterfactual, Turkish fusion (H2b)

| Language | bpe s0 | bpe s1 | bpe s2 | bpe s3 | bpe s4 | byte s0 | byte s1 | byte s2 | byte s3 | byte s4 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| tur-cf-identity | · | · | · | · | · | · | · | · | · | · | 0/10 |
| tur-cf-fusionalize | · | · | · | · | · | · | · | · | · | · | 0/10 |
| tur-cf-flexive | · | · | · | · | · | · | · | · | · | · | 0/10 |

## N-gram baseline, byte 5-gram

| Language | byte s0 | Done |
| --- | :-: | ---: |
| eng | · | 0/1 |
| deu | · | 0/1 |
| spa | · | 0/1 |
| por | · | 0/1 |
| fra | · | 0/1 |
| rus | · | 0/1 |
| pol | · | 0/1 |
| ell | · | 0/1 |
| hin | · | 0/1 |
| urd | · | 0/1 |
| ben | · | 0/1 |
| ory | · | 0/1 |
| pes | · | 0/1 |
| tam | · | 0/1 |
| tel | · | 0/1 |
| mal | · | 0/1 |
| tur | · | 0/1 |
| azj | · | 0/1 |
| uig | · | 0/1 |
| fin | · | 0/1 |
| hun | · | 0/1 |
| jpn | · | 0/1 |
| kor | · | 0/1 |
| cmn | · | 0/1 |
| mya | · | 0/1 |
| tha | · | 0/1 |
| vie | · | 0/1 |
| ind | · | 0/1 |
| jav | · | 0/1 |
| tgl | · | 0/1 |
| plt | · | 0/1 |
| mri | · | 0/1 |
| arb | · | 0/1 |
| heb | · | 0/1 |
| amh | · | 0/1 |
| aii | · | 0/1 |
| som | · | 0/1 |
| hau | · | 0/1 |
| swh | · | 0/1 |
| zul | · | 0/1 |
| yor | · | 0/1 |
| ibo | · | 0/1 |
| quy | · | 0/1 |
| gug | · | 0/1 |
| hat | · | 0/1 |
| tpi | · | 0/1 |
| quc | · | 0/1 |
| luo | · | 0/1 |
| ipk | · | 0/1 |
| epo | · | 0/1 |

## N-gram baseline, char 5-gram (registered refit)

| Language | byte s0 | Done |
| --- | :-: | ---: |
| eng | · | 0/1 |
| deu | · | 0/1 |
| spa | · | 0/1 |
| por | · | 0/1 |
| fra | · | 0/1 |
| rus | · | 0/1 |
| pol | · | 0/1 |
| ell | · | 0/1 |
| hin | · | 0/1 |
| urd | · | 0/1 |
| ben | · | 0/1 |
| ory | · | 0/1 |
| pes | · | 0/1 |
| tam | · | 0/1 |
| tel | · | 0/1 |
| mal | · | 0/1 |
| tur | · | 0/1 |
| azj | · | 0/1 |
| uig | · | 0/1 |
| fin | · | 0/1 |
| hun | · | 0/1 |
| jpn | · | 0/1 |
| kor | · | 0/1 |
| cmn | · | 0/1 |
| mya | · | 0/1 |
| tha | · | 0/1 |
| vie | · | 0/1 |
| ind | · | 0/1 |
| jav | · | 0/1 |
| tgl | · | 0/1 |
| plt | · | 0/1 |
| mri | · | 0/1 |
| arb | · | 0/1 |
| heb | · | 0/1 |
| amh | · | 0/1 |
| aii | · | 0/1 |
| som | · | 0/1 |
| hau | · | 0/1 |
| swh | · | 0/1 |
| zul | · | 0/1 |
| yor | · | 0/1 |
| ibo | · | 0/1 |
| quy | · | 0/1 |
| gug | · | 0/1 |
| hat | · | 0/1 |
| tpi | · | 0/1 |
| quc | · | 0/1 |
| luo | · | 0/1 |
| ipk | · | 0/1 |
| epo | · | 0/1 |

## Llama-style robustness (12 languages)

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| eng | · | 0/1 |
| rus | · | 0/1 |
| hin | · | 0/1 |
| tur | · | 0/1 |
| fin | · | 0/1 |
| jpn | · | 0/1 |
| cmn | · | 0/1 |
| tha | · | 0/1 |
| tam | · | 0/1 |
| arb | · | 0/1 |
| swh | · | 0/1 |
| tgl | · | 0/1 |

## UN 5 MB (G2)

| Language | bpe s0 | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | :-: | ---: |
| arb | · | · | · | 0/3 |
| cmn | · | · | · | 0/3 |
| eng | · | · | · | 0/3 |
| fra | · | · | · | 0/3 |
| rus | · | · | · | 0/3 |
| spa | · | · | · | 0/3 |

## UN 50 MB

| Language | bpe s0 | bpe s1 | bpe s2 | Done |
| --- | :-: | :-: | :-: | ---: |
| arb | · | · | · | 0/3 |
| cmn | · | · | · | 0/3 |
| eng | · | · | · | 0/3 |
| fra | · | · | · | 0/3 |
| rus | · | · | · | 0/3 |
| spa | · | · | · | 0/3 |

## UN 500 MB (G2), seed 0

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| arb | · | 0/1 |
| cmn | · | 0/1 |
| eng | · | 0/1 |
| fra | · | 0/1 |
| rus | · | 0/1 |
| spa | · | 0/1 |

## UN H1b + positive control, 5/50 MB

| Language | un-5mb bpe s0 | un-5mb bpe s1 | un-5mb bpe s2 | un-50mb bpe s0 | un-50mb bpe s1 | un-50mb bpe s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| eng-cf-identity | · | · | · | · | · | · | 0/6 |
| eng-cf-xov | · | · | · | · | · | · | 0/6 |
| eng-cf-sov | · | · | · | · | · | · | 0/6 |
| eng-cf-consistent_head_final | · | · | · | · | · | · | 0/6 |
| eng-cf-localshuffle | · | · | · | · | · | · | 0/6 |
| eng-cf-localshuffle_p25 | · | · | · | · | · | · | 0/6 |
| eng-cf-localshuffle_p10 | · | · | · | · | · | · | 0/6 |
| eng-cf-parsenoise | · | · | · | · | · | · | 0/6 |

## UN H1b + positive control, 500 MB seed 0

| Language | bpe s0 | Done |
| --- | :-: | ---: |
| eng-cf-identity | · | 0/1 |
| eng-cf-xov | · | 0/1 |
| eng-cf-sov | · | 0/1 |
| eng-cf-consistent_head_final | · | 0/1 |
| eng-cf-localshuffle | · | 0/1 |
| eng-cf-localshuffle_p25 | · | 0/1 |

## OpenSubtitles 5 MB / S_max (G2 secondary)

| Language | os-5mb bpe s0 | os-5mb bpe s1 | os-5mb bpe s2 | os-smax bpe s0 | os-smax bpe s1 | os-smax bpe s2 | Done |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | ---: |
| arb | · | · | · | · | · | · | 0/6 |
| cmn | · | · | · | · | · | · | 0/6 |
| eng | · | · | · | · | · | · | 0/6 |
| fra | · | · | · | · | · | · | 0/6 |
| rus | · | · | · | · | · | · | 0/6 |
| spa | · | · | · | · | · | · | 0/6 |
| tur | · | · | · | · | · | · | 0/6 |
| pes | · | · | · | · | · | · | 0/6 |
| hun | · | · | · | · | · | · | 0/6 |
| fin | · | · | · | · | · | · | 0/6 |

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

## Other runs (not in configs/expected_runs.yaml)

| Arm | Language | Tokenizer | Seed | Status |
| --- | --- | --- | ---: | :-: |
| bible-pilot | cmn | byte | 0 | 📦 |
| bible-pilot | eng | byte | 0 | 📦 |
| bible-pilot | hin | byte | 0 | ❌ |
| bible-pilot | mal | byte | 0 | ❌ |
| bible-pilot | mya | byte | 0 | ❌ |
| un-pilot | eng | bpe | 0 | 📦 |

