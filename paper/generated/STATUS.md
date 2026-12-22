# Paper results status (generated)

Source: interim build 2026-12-22 05:33 UTC from main 810da03a48, 460 runs.

## Arm completeness

- Bible, 50 languages: 187/300 (partial, provisional)
- Bible extras (script controls): 6/12 (partial, provisional)
- Bible extra translations (G3): 20/24 (partial, provisional)
- Bible counterfactual, English (H4): 25/75 (partial, provisional)
- Bible counterfactual, Hindi: 0/50 (not started)
- Bible counterfactual, Turkish fusion (H2b): 13/30 (partial, provisional)
- N-gram baseline, byte 5-gram: 50/50 (complete)
- N-gram baseline, char 5-gram (registered refit): 50/50 (complete)
- Llama-style robustness (12 languages): 12/12 (complete)
- UN 5 MB (G2): 3/18 (partial, provisional)
- UN 50 MB: 0/18 (not started)
- UN 500 MB (G2), seed 0: 0/6 (not started)
- UN H1b + positive control, 5/50 MB: 0/48 (not started)
- Capacity arm, ~40M model at UN 50 MB (secondary): 0/2 (not started)
- UN H1b + positive control, 500 MB seed 0: 0/6 (not started)
- OpenSubtitles 5 MB / S_max (G2 secondary): 18/60 (partial, provisional)
- UN 500 MB seeds 1-2 (later): 0/22 (not started)

## Tests

- H1b: pending (runs not started; 0/76 runs)
- H1: **inconclusive** (provisional); scenario `h1.md` ## Inconclusive; 0 placeholder(s) left for a person
- H2: pending (no verdict yet; 187/300 runs)
- H2b: **supported** (provisional); scenario `h2b.md` ## Supported; 6 placeholder(s) left for a person
- H3: **inconclusive** (provisional); scenario `h3.md` ## Inconclusive; 9 placeholder(s) left for a person
- H4: **inconclusive** (interim state text, no scenario)
- G1a: pending (no verdict yet; 187/300 runs)
- G2: pending (no verdict yet; 3/46 runs)
- G3: pending (no verdict yet; 207/324 runs)

## Figures

- fig0_h1b_scale: sim
- fig1_learning_curves: prov
- fig2_rankings: prov
- fig3_tokenizer_agreement: prov
- fig4a_scale_un: sim
- fig4b_scale_opensubtitles: sim
- fig5_counterfactual: prov
- fig6_ngram_baseline: prov
