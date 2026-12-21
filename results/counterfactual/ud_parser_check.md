# Counterfactual transforms: parser accuracy and gold-vs-parsed agreement

Run [50716048187](https://github.com/pikulsomesh/same-content-different-grammar/actions/runs/50716048187) (PR 91 branch): Stanza 1.15.1 (resources 1.15.0, default packages), torch 2.9.1 CPU, gold tokenization, UD r2.15 dev sets (en_ewt-ud-dev, hi_hdtb-ud-dev). Agreement is whole-sentence exact match of the rendered output.

| language | words | UPOS | UAS | LAS |
| --- | --- | --- | --- | --- |
| eng | 25149 | 96.8% | 90.9% | 88.3% |
| hin | 35217 | 97.9% | 95.7% | 92.9% |

Coverage = share of sentences the variant changes. Agreement = share whose output from the predicted parse equals the output from the gold parse; 'agreement (changed)' is restricted to sentences the gold variant changes.

| language | variant | coverage (gold) | coverage (parsed) | agreement | agreement (changed) |
| --- | --- | --- | --- | --- | --- |
| eng | identity | 0.0% | 0.0% | 100.0% | n/a |
| eng | sov | 59.0% | 59.5% | 83.1% | 73.9% |
| eng | xov | 69.4% | 69.6% | 78.5% | 70.2% |
| eng | vso | 61.0% | 60.9% | 89.0% | 83.0% |
| eng | postpositions | 49.4% | 50.0% | 89.4% | 80.1% |
| eng | relcl_pre | 9.6% | 10.2% | 96.1% | 71.9% |
| eng | head_final | 51.4% | 52.1% | 87.3% | 77.0% |
| eng | gender_add | 73.7% | 73.4% | 86.5% | 82.3% |
| eng | case | 51.2% | 51.3% | 91.2% | 85.5% |
| eng | case_pron | 68.4% | 68.2% | 88.7% | 84.4% |
| eng | sov_case_pron | 69.0% | 69.0% | 78.7% | 70.1% |
| eng | sov_case | 63.4% | 63.8% | 79.6% | 69.8% |
| eng | vso_case | 66.6% | 66.7% | 84.4% | 77.7% |
| eng | consistent_head_final | 74.9% | 75.0% | 73.2% | 64.8% |
| eng | prodrop | 37.9% | 38.1% | 98.4% | 97.2% |
| hin | identity | 0.0% | 0.0% | 100.0% | n/a |
| hin | svo | 74.9% | 72.6% | 70.2% | 63.6% |
| hin | vso | 97.0% | 96.6% | 68.1% | 67.6% |
| hin | prepositions | 96.7% | 96.7% | 81.4% | 80.8% |
| hin | relcl_post | 2.0% | 2.5% | 99.0% | 81.8% |
| hin | head_initial | 96.8% | 96.9% | 80.7% | 80.1% |
| hin | gender_remove | 56.8% | 56.9% | 94.5% | 90.8% |
| hin | prodrop | 19.7% | 19.3% | 98.3% | 93.6% |
| hin | romanize | 100.0% | 100.0% | 100.0% | 100.0% |
| hin | ipa | 100.0% | 100.0% | 100.0% | 100.0% |
