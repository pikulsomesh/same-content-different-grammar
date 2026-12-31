# UN H1b: share of sentences each variant changes, per split

Copied from the step summary of the `build` job of un-counterfactual.yml run 50879859129 (21 Dec 2026), the
build whose variants every UN H1b, positive-control and parse-noise run trained and was scored on
(`data/un/build_un_hosted.sh 50879859129`). The same table is in that run's `un-eng-cf-report` artifact
(cf_stats.json per variant), which expires after 90 days.

| split | lines | xov | sov | consistent_head_final | localshuffle | localshuffle_p25 | localshuffle_p10 | parsenoise |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train_500MB | 2661266 | 87.9% | 72.6% | 95.0% | 99.8% | 26.8% | 10.8% | 25.8% |
| train_5MB | 26369 | 89.8% | 75.8% | 95.7% | 99.8% | 27.9% | 11.3% | 26.1% |
| train_50MB | 266198 | 88.3% | 73.6% | 95.0% | 99.8% | 26.9% | 10.9% | 25.8% |
| valid | 4791 | 91.9% | 75.9% | 96.4% | 99.9% | 27.6% | 11.7% | 25.2% |
| test | 10532 | 82.5% | 69.4% | 92.6% | 98.5% | 25.9% | 10.5% | 25.8% |

The registered 100-sentence hand check per size (prereg §5 H1b, "Limits") was prepared by the build
(`eng-cf-handcheck/*.tsv`, empty `ok_*` columns; `.github/workflows/un-cf-handcheck.yml` prints a sample) but no
person filled it in, so no hand-check accuracy exists for this version.
