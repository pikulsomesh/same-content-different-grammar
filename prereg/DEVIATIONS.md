# Deviations log

Every change to `PREREGISTRATION.md` after the `prereg-v1` tag is listed here, newest first, with the reason and whether it was made before or after the affected results were seen.

| Date | Section | Change | Reason | Results seen before change? |
| --- | --- | --- | --- | --- |
| 2026-12-20 | §6 G2 | Pre-freeze change. G2 gate computed on the 6 content-identical UN languages only (5 vs 500 MB); the 10-language OpenSubtitles set is reported separately as secondary, never pooled with UN. | UN and OpenSubtitles are not the same content; OpenSubtitles is adapted rather than strictly translated. Default set without waiting on Somesh; he may revisit. | No (no results exist) |
| 2026-12-20 | §5 H4 | Pre-freeze change. Removing gender agreement from Hindi moved from confirmatory to exploratory (lossy). Adding gender to English stays confirmatory. | Hindi verb agreement is often the only marker of a subject's gender, so removal deletes information, which breaks the information-preserving rule. | No (no results exist) |
