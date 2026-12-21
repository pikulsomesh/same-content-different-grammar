# Interim analysis (provisional)

> **Provisional.** Conclusions here are interim looks at an incomplete study. No gate verdict, ranking or hypothesis result is final until every run of its arm is in (see *Arm completeness*). Interim looks do not change the registered plan: this page runs the frozen pipeline (`scripts/analyze.py`, `src/scdg/analysis/`) unchanged on the eligible runs.

Generated 2026-12-21 16:32 UTC by `scripts/interim.py` from `results/` at main `d235704e89`.

Pre-registration tag `prereg-v1`: `3c66f094a4`. Only runs trained from that commit or later are included (held-out test-book results exist only after the tag).

Runs found under results/: 176; included: **0**; left out: 176. Per-run list: [`runs_considered.csv`](runs_considered.csv).

## Arm completeness

| Group | Arm | Eligible runs | State |
|---|---|---|---|
| Bible, 50 languages | bible | 0 / 300 | not started |
| Bible extras (script controls) | bible | 0 / 12 | not started |
| Bible extra translations (G3) | bible-xt | 0 / 24 | not started |
| Bible counterfactual, English (H4) | bible-cf | 0 / 75 | not started |
| Bible counterfactual, Hindi | bible-cf | 0 / 50 | not started |
| Bible counterfactual, Turkish fusion (H2b) | bible-cf | 0 / 30 | not started |
| N-gram baseline, byte 5-gram | bible-ngram | 0 / 50 | not started |
| N-gram baseline, char 5-gram (registered refit) | bible-ngram-char | 0 / 50 | not started |
| Llama-style robustness (12 languages) | bible-llama | 0 / 12 | not started |
| UN 5 MB (G2) | un-5mb | 0 / 18 | not started |
| UN 50 MB | un-50mb | 0 / 18 | not started |
| UN 500 MB (G2), seed 0 | un-500mb | 0 / 6 | not started |
| UN H1b + positive control, 5/50 MB | un-5mb, un-50mb | 0 / 48 | not started |
| UN H1b + positive control, 500 MB seed 0 | un-500mb | 0 / 6 | not started |
| OpenSubtitles 5 MB / S_max (G2 secondary) | os-5mb, os-smax | 0 / 60 | not started |
| UN 500 MB seeds 1-2 (later) *(later)* | un-500mb | 0 / 22 | not started |

## Runs included

_None._

## Runs left out

| Arm | Language | Tokenizer | Seed | Commit | Left out because |
|---|---|---|---|---|---|
| bible-ngram | aii | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | amh | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | arb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | arb-latn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | azj | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ben | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | cmn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | cmn__cmnfeb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | deu | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ell | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-case | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-case_pron | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-consistent_head_final | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-gender_add | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-head_final | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-identity | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-postpositions | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-prodrop | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-relcl_pre | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-sov | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-sov_case | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-sov_case_pron | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-vso | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-vso_case | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng-cf-xov | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | eng__engwebp | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | epo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | fin | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | fra | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | gug | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hat | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hau | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | heb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-gender_remove | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-head_initial | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-identity | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-ipa | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-prepositions | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-prodrop | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-relcl_post | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-romanize | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-svo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin-cf-vso | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hin__hin2017 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | hun | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ibo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ind | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ind__indags | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ipk | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | jav | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | jpn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | kor | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | luo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | mal | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | mri | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | mya | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | ory | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | pes | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | plt | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | pol | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | por | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | quc | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | quy | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | rus | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | som | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | spa | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | spa__spaRV1909 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | swh | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | swh__swhulb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tam | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tam__tam2017 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tel | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tgl | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tha | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tpi | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tur | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tur-cf-flexive | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tur-cf-fusionalize | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | tur-cf-identity | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | uig | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | uig-latn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | urd | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | vie | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | vie__vie1934 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | yor | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram | zul | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | aii | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | amh | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | arb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | arb-latn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | azj | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ben | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | cmn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | cmn__cmnfeb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | deu | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ell | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-case | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-case_pron | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-consistent_head_final | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-gender_add | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-head_final | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-identity | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-postpositions | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-prodrop | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-relcl_pre | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-sov | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-sov_case | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-sov_case_pron | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-vso | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-vso_case | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng-cf-xov | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | eng__engwebp | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | epo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | fin | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | fra | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | gug | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hat | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hau | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | heb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-gender_remove | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-head_initial | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-identity | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-ipa | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-prepositions | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-prodrop | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-relcl_post | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-romanize | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-svo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin-cf-vso | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hin__hin2017 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | hun | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ibo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ind | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ind__indags | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ipk | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | jav | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | jpn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | kor | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | luo | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | mal | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | mri | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | mya | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | ory | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | pes | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | plt | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | pol | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | por | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | quc | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | quy | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | rus | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | som | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | spa | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | spa__spaRV1909 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | swh | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | swh__swhulb | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tam | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tam__tam2017 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tel | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tgl | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tha | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tpi | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tur | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tur-cf-flexive | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tur-cf-fusionalize | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | tur-cf-identity | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | uig | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | uig-latn | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | urd | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | vie | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | vie__vie1934 | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | yor | byte | 0 | — | training commit not recorded or not found in the repository |
| bible-ngram-char | zul | byte | 0 | — | training commit not recorded or not found in the repository |

## Analysis

_Nothing to analyse yet._
