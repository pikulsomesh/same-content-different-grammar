# Licensing and release checklist (brief §15, extended)

Status as of December 20, 2026. ✅ done · 🟡 partly / needs a check · ⬜ not started.

| # | Item | Status | Evidence / next step |
| --- | --- | --- | --- |
| 1 | eBible: per-translation licenses checked before redistributing derived data | 🟡 | `release/bible_licenses.csv`: 36 weights+metrics, 13 metrics only, 1 pending (`zul`). Next: identify the Zulu edition; confirm `fin` and `kor` with the Bible societies (overrides file) |
| 2 | UN Parallel Corpus: acknowledge the UN; cite Ziemski et al. (2016) | ✅ | Acknowledgement text in `scdg.release.licenses.ARM_SOURCES` and model cards; citation in `paper/` |
| 3 | OpenSubtitles (added Dec 20): link opensubtitles.org, cite Lison & Tiedemann (2016), no redistribution | ✅ | Metrics-only policy enforced by `run_license("opensubs", ...)`; link must appear in the paper |
| 4 | Generator license (Apache 2.0) confirmed on the model card | 🟡 | Gemma 4, Qwen 3.5, Apertus 1.5 checked Dec 20 (project notes). Re-check the chosen model's card and pin its revision at generation time |
| 5 | NVIDIA free-tier trial terms permit building a research dataset | ✅ (answer: **no**) | Trial terms allow internal evaluation only and forbid distributing generated content: bake-off only. Released corpus must come from Bedrock or self-hosting |
| 6 | GitHub hosted-runner use limited to tests, pilots, Bible arm, short overflow | 🟡 | Bible arm accepted as a gray area (decision log, Dec 20); concurrency capped. Keep weights artifacts license-gated |
| 7 | Claude outputs never enter training data or the released corpus | ✅ | Policy in `CONTRIBUTING.md`; restated in every dataset card |
| 8 | Evaluation-set licenses noted (XM3600, FLORES+, MASSIVE, Belebele, MultiBLiMP) | ✅ | `data/eval/README.md`, `release/LICENSES.md`. FLORES+ files never committed or uploaded |
| 9 | Model weights released only where the training text allows it | ✅ | `scripts/release/hf_push.py` stages weights only for `weights+metrics` runs; tests in `tests/test_release.py` |
| 10 | Typology sources credited (WALS, Grambank, Glottolog, byte premium, URIEL) | ✅ | `typology/SOURCES.md` |
| 11 | Hugging Face: token from Somesh, namespace chosen, first upload private and reviewed | ⬜ | Needs Somesh: HF token and namespace. Upload only after he says go |
| 12 | Anonymous mirror for NeurIPS review builds with zero identity leaks | ✅ | `scripts/release/anonymize.py` (CI test builds it on every PR); plan in `release/ANONYMOUS_MIRROR.md` |
| 13 | Paper appendix: per-language translation, holder and license table | ⬜ | Generate from `release/bible_licenses.csv` once the selection freezes |
| 14 | Camera-ready: de-anonymize code and data links | ⬜ | After acceptance (NeurIPS policy) |
