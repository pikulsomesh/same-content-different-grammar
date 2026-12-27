# Paper results status (generated)

Source: interim build 2026-12-27 07:37 UTC from main 822aa4e79a, 820 runs.

## Arm completeness

- Bible, 50 languages: 300/300 (complete)
- Bible extras (script controls): 12/12 (complete)
- Bible extra translations (G3): 24/24 (complete)
- Bible counterfactual, English (H4): 75/75 (complete)
- Bible counterfactual, Hindi: 50/50 (complete)
- Bible counterfactual, Turkish fusion (H2b): 30/30 (complete)
- Synthetic, 50 languages (G3 failed; confirmatory replication of H1-H3): 0/300 (not started)
- Synthetic counterfactual, English (H4 replication): 0/75 (not started)
- Synthetic counterfactual, Hindi (H4 replication): 0/50 (not started)
- Synthetic counterfactual, Turkish fusion (H2b replication): 0/30 (not started)
- N-gram baseline, byte 5-gram: 50/50 (complete)
- N-gram baseline, char 5-gram (registered refit): 50/50 (complete)
- Llama-style robustness (12 languages): 12/12 (complete)
- UN 5 MB (G2): 18/18 (complete)
- UN 50 MB: 11/18 (partial, provisional)
- UN 500 MB (G2), seed 0: 1/6 (partial, provisional)
- UN H1b + positive control, 5/50 MB: 42/48 (partial, provisional)
- UN H1b + positive control, 500 MB seed 0: 2/6 (partial, provisional)
- OpenSubtitles 5 MB / S_max (G2 secondary): 60/60 (complete)
- UN 500 MB seeds 1-2 (later): 0/22 (not started)
- Capacity arm, ~40M at UN 50 MB (secondary, Mac Mini): 2/2 (complete)

## Tests

- H1b: **inconclusive** (provisional); scenario `h1b.md` ## Scenario 6; 2 placeholder(s) left for a person
- H1: **inconclusive**; scenario `h1.md` ## Inconclusive; 0 placeholder(s) left for a person
- H2: **inconclusive**; scenario `h2.md` ## Inconclusive; 3 placeholder(s) left for a person
- H2b: **supported**; scenario `h2b.md` ## Supported; 6 placeholder(s) left for a person
- H3: **inconclusive**; scenario `h3.md` ## Inconclusive; 9 placeholder(s) left for a person
- H4: **refuted**; scenario `h4.md` ## Refuted; 9 placeholder(s) left for a person
- G1a: **pass**; scenario `gates.md` ## G1a / ### Pass; 0 placeholder(s) left for a person
- G2: pending (no verdict yet; 19/46 runs)
- G3: **fail**; scenario `gates.md` ## G3 / ### Fail; 2 placeholder(s) left for a person

## Figures

- fig0_h1b_scale: prov
- fig1_learning_curves: final
- fig2_rankings: final
- fig3_tokenizer_agreement: final
- fig4a_scale_un: prov
- fig4b_scale_opensubtitles: final
- fig5_counterfactual: final
- fig6_ngram_baseline: final
