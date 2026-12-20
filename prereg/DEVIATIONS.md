# Deviations log

Every change to `PREREGISTRATION.md` after the `prereg-v1` tag is listed here, newest first, with the reason and whether it was made before or after the affected results were seen.

| Date | Section | Change | Reason | Results seen before change? |
| --- | --- | --- | --- | --- |
| 2026-12-20 | §3 | Pre-freeze change. Bible split aligned with data/bible/prepare_bible.py: NT only (6,853 units); test = GAL EPH PHP COL 1TH 2TH JAS 1PE (685 units, 10%); dev = 1TI 2TI TIT 2PE JUD (RQ4 selection only); ROM, 1CO, HEB move to training. | One split across data code and pre-registration; the implemented split spreads test units over several authors. The pilot excluded both candidate sets. | No (no results exist) |
| 2026-12-20 | §3 | Pre-freeze change. Context length 256 tokens → 1,024 positions, each verse one sequence, never truncated (logged truncations must be 0). Pilot selection rule cited (scripts/sweep/aggregate.py). | A 256 cap would truncate byte-level abugida verses (~480 bytes) and corrupt verse surprisal; padding to the longest verse means no extra compute. | No (no results exist) |
| 2026-12-20 | §7 | Pre-freeze change. RQ4 selection rule in counterfactual/RQ4.md registered as exploratory but fixed; selection only on a dev split of held-out books disjoint from test books. | Prevents RQ4 from becoming a search over combinations and avoids double dipping. | No (no results exist) |
| 2026-12-20 | §6 G2 | Pre-freeze change. G2 gate computed on the 6 content-identical UN languages only (5 vs 500 MB); the 10-language OpenSubtitles set is reported separately as secondary, never pooled with UN. | UN and OpenSubtitles are not the same content; OpenSubtitles is adapted rather than strictly translated. Default set without waiting on Somesh; he may revisit. | No (no results exist) |
| 2026-12-20 | §5 H4 | Pre-freeze change. Removing gender agreement from Hindi moved from confirmatory to exploratory (lossy). Adding gender to English stays confirmatory. | Hindi verb agreement is often the only marker of a subject's gender, so removal deletes information, which breaks the information-preserving rule. | No (no results exist) |
