# Counterfactual transforms: parser accuracy and gold-vs-parsed agreement

Run [50707336635](https://github.com/pikulsomesh/same-content-different-grammar/actions/runs/50707336635): Stanza 1.15.1 (resources 1.15.0, default packages), torch 2.9.1 CPU, gold tokenization, UD r2.15 dev sets (en_ewt-ud-dev, hi_hdtb-ud-dev). Agreement is whole-sentence exact match of the rendered output.

| language | words | UPOS | UAS | LAS |
| --- | --- | --- | --- | --- |
| eng | 25149 | 96.8% | 90.9% | 88.3% |
| hin | 35217 | 97.9% | 95.7% | 92.9% |

Coverage = share of sentences the variant changes. Agreement = share whose output from the predicted parse equals the output from the gold parse; 'agreement (changed)' is restricted to sentences the gold variant changes.

| language | variant | coverage (gold) | coverage (parsed) | agreement | agreement (changed) |
| --- | --- | --- | --- | --- | --- |
| eng | identity | 0.0% | 0.0% | 100.0% | n/a |
| eng | sov | 59.0% | 59.5% | 82.4% | 72.7% |
| eng | vso | 61.0% | 60.9% | 87.9% | 81.3% |
| eng | postpositions | 49.4% | 50.0% | 88.0% | 77.1% |
| eng | relcl_pre | 9.6% | 10.2% | 95.9% | 69.3% |
| eng | head_final | 51.4% | 52.1% | 86.3% | 75.1% |
| eng | gender_add | 73.7% | 73.4% | 86.5% | 82.3% |
| eng | case | 51.2% | 51.3% | 91.2% | 85.5% |
| eng | case_pron | 68.4% | 68.2% | 88.7% | 84.4% |
| eng | sov_case_pron | 69.0% | 69.0% | 78.3% | 69.5% |
| eng | sov_case | 63.4% | 63.8% | 79.1% | 68.9% |
| eng | vso_case | 66.6% | 66.7% | 83.5% | 76.4% |
| eng | prodrop | 37.9% | 38.1% | 98.4% | 97.2% |
| hin | identity | 0.0% | 0.0% | 100.0% | n/a |
| hin | svo | 74.9% | 72.6% | 69.2% | 62.3% |
| hin | vso | 97.0% | 96.6% | 67.4% | 66.9% |
| hin | prepositions | 96.7% | 96.7% | 77.6% | 76.9% |
| hin | relcl_post | 2.0% | 2.5% | 98.9% | 78.8% |
| hin | head_initial | 96.8% | 96.9% | 77.0% | 76.3% |
| hin | gender_remove | 56.8% | 56.9% | 94.5% | 90.8% |
| hin | prodrop | 19.7% | 19.3% | 98.3% | 93.6% |
| hin | romanize | 100.0% | 100.0% | 100.0% | 100.0% |
| hin | ipa | 100.0% | 100.0% | 100.0% | 100.0% |
