# Independent statistical review of the registered analysis (December 21, 2026)

Scope: `prereg/PREREGISTRATION.md` (v0 with PR 30) against `src/scdg/analysis/` (`confirmatory.R`, `export.py`,
`gates.py`, `load.py`) and `analysis/power-simulation.md`. Known-effect recovery checks are in
`tests/analysis/test_recovery.py` and run in CI.

## Matches the registration

| Item | Check |
| --- | --- |
| H1 model | `log2 b ~ word order + log byte premium + script type + translation style + (1|verse) + (1|family) + (1|lang) + (1|lang:seed)`, REML, Satterthwaite df; SOV vs SVO coefficient; TOST ±0.070 with 90% CI; verdict rules as written. Simulation on the real 49-language sample: with SOV entangled with abugida script and a zero word-order effect, the primary CI covers 0 and the unadjusted model shows the spurious penalty; a planted +0.15 is recovered and refuted. df ≈ 39 (language level), not verse level. |
| H2 | Same structure on tokenizer B, agglutinative vs fusional (reference fusional), writing block included; interaction and flexivity secondaries present. |
| H3 | Language means, ML, `(1|family)`, adjusted marginal R² gain per block, D with a two-stage family bootstrap. |
| H4 | Step 1 TOST and step 2 `auc ~ variant + (1|verse) + (1|seed) + (1|variant:seed)`; Holm over confirmatory transforms that pass step 1; speed SESOI 2% of identity AUC; signed predictions one-sided. Null simulation (150 draws, run SD 0.05, 5 seeds): rejection rate 0.06, so the run-level term keeps verses from acting as replicates. |
| H1b | Per-size TOST with document, seed and run intercepts; joint model across sizes when 500 MB has one seed; slope over log2 size. |
| Gates | G1a min over 6 seed-pair rhos; G1b reported; G2 UN six, provisional seed-0 rule; decision table as registered. |
| Convergence fallback | default → bobyqa → Nelder–Mead → drop seed-within-language → family fixed; model used is reported. |

## Fixed in this PR

1. **CI never ran the analysis tests or the R models.** CI installed neither the `analysis` extras nor R, so
   `tests/analysis/` was skipped. CI now installs R with lme4, lmerTest and jsonlite from Ubuntu packages.
2. **Failed-run rule (prereg section 8) was not applied.** Failed runs were flagged but stayed in every model,
   and a replacement seed (3, 4, ...) would have entered beside them, giving that language 4 seeds and extra
   G1a seed pairs. `load.registered_runs` now puts the replacement in the failed run's place, keeps a failed run
   (flagged) only when no successful replacement exists, and G1a pairs seeds by slot.
3. **G3 counted translation variance as language variance.** The 50 language means each come from one
   translation, so their spread contains between-translation and seed variance as well. The share now uses
   method-of-moments variance components; the naive ratio is reported as `share_naive`. With a true share of
   0.20 the old formula gave about 0.17, so it would pass a gate that should fail.
4. **H1b positive control with one seed used a document-level CI only** (no run variance), so the pass rule
   "95% CI above +0.070" was anti-conservative at 500 MB. It now borrows run variance from the 5 and 50 MB tiers
   through the same joint model as the SOV contrast and is marked provisional.

## Points for the pre-registration (sent to the pre-registration thread)

See the thread message of December 21, 2026; summary:

- H4 AUC unit: §4 defines AUC on the run's mean test-set curve, but the H4 model is per verse
  (normalized per-verse AUC, then averaged by the model). The text should say the step-2 outcome is per-verse
  normalized AUC (the code's choice) or change the code.
- Holm-adjusted CI: Holm has no exact compatible CI; the code uses the rank-specific level α/(m−k+1)
  (Bonferroni for the smallest p). The text should name this rule.
- Script type has singleton levels (logographic: Mandarin; mixed: Japanese), so in H1 and H2 these two
  languages are fitted exactly by their own dummy and give no information on the tested contrast.
- G3 wording: "between-language variance" should be stated as a variance component (fix 3).
