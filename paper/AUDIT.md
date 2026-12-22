# Paper claims audit (Dec 22, 2026)

Every method claim and number in `paper/sections/` and `paper/tables/` was checked against
`configs/`, `src/scdg/`, `data/`, committed `results/` (main at `3a153fd`, 112-run results PR 140),
`prereg/PREREGISTRATION.md` (sha256 `7d29f41c…`, identical to the `prereg-v1` tag),
`prereg/DEVIATIONS.md`, and the cited papers' landing pages. About 350 claims match; this file lists
only the ones that do not. Results placeholders (`\result`, `\rr`) were not audited, since they hold no
numbers yet.

Severity: **wrong** = contradicts code, data or prereg; **stale** = was true, now superseded;
**minor** = imprecise; **unverifiable** = no source in the repo.

Line numbers are 1-based within each file in `paper/sections/` unless another path is given.

## 1. Main text (sections 00–09)

| # | Where | Paper says | Source says | Sev. | Fix |
|---|---|---|---|---|---|
| M1 | 03_design:12; 07_results:15–16 (fig:h1b caption) | held-out unit is "a UN document"; "bits per held-out UN document" | UN held-out items are single sentences with ids `<document>#<row>` (data/un/README.md:43–47; scale.yaml `block_size` comment "one sentence or subtitle line per item") | wrong | "(a verse, or a sentence of a held-out UN document)"; caption "per held-out UN sentence" |
| M2 | 03_design:80–81 | training text "0.66 MB (Mandarin) to 3.7 MB (Burmese)" | meta.json `train_bytes`: cmn 647,255; mya 2,844,342; tam 2,841,720. 3.7 MB predates the zero-width-space removal | stale | "from 0.65 MB (Mandarin) to 2.84 MB (Burmese)". Same fix in app_design_data:76–77 and data/bible/README.md |
| M3 | 03_design:90–91 | "a registered simulation gives a 6–9% chance of a supported H1 when the true effect is zero" | prereg §5 H1 power table: 6–9% holds only at residual SD 0.10; it is 37–50% at 0.07 and 86–91% at 0.05 | minor (reads as unconditional) | "…a 6–9% chance… when the true effect is zero and the residual between-language SD is 0.10 (37–50% at 0.07)" |
| M4 | 09_limitations:12–13 | "23–30% of the sentences that the confirmatory word-order edits change do not come out in the intended order" | ud_parser_check.md, confirmatory word-order edits on changed sentences: SOV 73.9, X-O-V 70.2, VSO 83.0, head-direction 77.0, SOV+case_pron 70.1, Hindi head-initial 80.1, so disagreement is 17–30%. The metric is agreement with the gold-parse output, not "intended order" | wrong | "17–30% of the sentences that the confirmatory word-order edits change come out differently from predicted and from gold parses" |
| M5 | 09_limitations:5–6 (and app_limitations:8) | "most UN languages are translated from English" | nothing in the repo or cited work supports this; UN documents are drafted mainly but not only in English | unverifiable | "UN texts are translations, mostly from an English or French original" with a citation, or "UN texts are official translations of one source document" |
| M6 | 00_abstract:15–16; 01_intro:75 | "registered before any reported run was trained" | holds: tag commit `3c66f09` (07:44 UTC Dec 21), tag object pushed 14:22 UTC; every committed run has `eval_split: test`, `untagged_test_override: false`; first runs merged 22:31 UTC (PR 126). After the tag, PR 125 changed the counterfactual renderer and the variant data was rebuilt (DEVIATIONS row 2) | OK; disclose | Keep the claim, and list PR 125 under the "Deviations after the freeze" paragraph (see D5) |

## 2. Design appendix and prereg appendix

| # | Where | Paper says | Source says | Sev. | Fix |
|---|---|---|---|---|---|
| D1 | D_gate_and_prereg:17–18 | H1b counts only "if the local-shuffle positive control costs more than the bounds at 500 MB (95% CI above +0.070), and is reported as uninformative otherwise" | prereg §5 H1b positive control: sensitivity at a size if some dose has an estimate in [+0.070, +0.140] with 95% CI excluding 0; 500 MB inferred from 5/50 MB unless p=0.25 runs there; otherwise "level result of unverified sensitivity". Also contradicts the paper's own 03_design:46–47 and app_design_questions:100–103 | wrong | "a supported H1b counts as evidence of no 5% word-order cost only at sizes where some positive-control dose has an estimate between +0.070 and +0.140 with a 95% CI excluding 0 (at 500 MB inferred from 5 and 50 MB unless the 25% dose runs there); elsewhere it is a level result of unverified sensitivity." |
| D2 | D_gate_and_prereg:15–16 | refutation clause for H1b | prereg applies Holm across the three sizes | wrong (omission) | insert "after Holm correction across the three sizes," before "the 95% CI excludes 0" |
| D3 | D_gate_and_prereg:19–20 | "H2b: as H1 … under both tokenizers" | prereg §5 H2b: BPE gives the verdict, bytes reported beside it, a disagreement is "tokenizer-dependent"; app_design_questions:112 agrees with prereg | wrong | "H2b: as H1, on Turkish fusionalized minus Turkish identity; the BPE result gives the verdict, the byte result is reported beside it, and a disagreement is described as tokenizer-dependent." |
| D4 | D_gate_and_prereg:20–21 | H3 "supported if the bootstrap 95% CI of the difference in ΔR² lies above 0, refuted if below" | prereg §5 H3 and confirmatory.R:434–465: intersection–union test over 3 blocks with one-sided bounds; refuted after Holm across blocks | wrong | "For H3: supported if, for each of the syntax, morphology and pragmatics blocks, the one-sided 95% lower bound (language-level bootstrap) of the writing-system gain minus that block's gain lies above 0; refuted if, after Holm correction across the three blocks, some difference has its upper bound below 0; inconclusive otherwise." |
| D5 | D_gate_and_prereg:104–105, :47–48 | "\tbd{… none so far}"; "All were made before the prereg-v1 tag" | DEVIATIONS rows 1–3 are after the tag commit: (a) synthetic-arm composition fixed (20 languages in 4 word-order × morphology cells), 106 Bible runs existed, no gate value computed; (b) PR 125 renderer punctuation-spacing fix, variant data rebuilt and affected runs retrained, results not seen; (c) scale lr×batch check ran after freeze commit, before tag push (winner lr 1e-3, batch 32) | stale | replace the tbd with those three entries, each with "results seen: no" |
| D6 | D_gate_and_prereg:5 | "\tbd{date and SHA-256 hash of the file}" | tag `prereg-v1` on commit `3c66f094`, tagged 2026-12-21 14:22 UTC; PREREGISTRATION.md sha256 `7d29f41cf557d6cc4bb951f4d80d2c5c9df849ffe9db0593e17838a48572e61d` (checked against `git show prereg-v1:…`) | fill | "tag prereg-v1 (December 21, 2026, 14:22 UTC; commit 3c66f094; SHA-256 7d29f41c…e61d)". prereg/README.md still says "not yet frozen" |
| D7 | D_gate_and_prereg:46, table row 77 | "lists every change"; row "SOV vs identity" | table omits pre-tag rows: H1b primary switched to X-O-V with graded dose and parse-noise control; 70% parser threshold; H3 as IUT + wild cluster bootstrap + singular-fit rule; 7-member H4 Holm family; tur-cf-flexive; scale 512-position truncation; loader config checks | stale | change to "lists the main changes … condensed from prereg/DEVIATIONS.md, which is complete", and row 77 to "verb-final (X-O-V) vs identity; S-O-V-X secondary" |
| D8 | D_gate_and_prereg:90 | "Byte models grow to about 3.0M parameters" | all 30 byte meta.json: 1,612,672; paper's own app_design_models:23 says 1.61M | wrong | "Byte models get a larger position table (1.61M parameters at the frozen width 128)." |
| D9 | app_design_models:19 | Llama "matches GPT-2's within 0.01%" | SwiGLU width 345 (config.py:61–74): Llama core 793,216 vs GPT-2 793,344, gap 0.016% | wrong | "within 0.02% (793,216 against 793,344)" |
| D10 | app_design_models:28–29 | byte tokenizer "for 12 languages in the larger arms" | configs/expected_runs.yaml: every UN, H1b, OpenSubtitles and Llama arm is BPE only; bytes in Bible 50 + 2 script controls + Turkish H2b | wrong | "used for all 50 languages and the two script controls in the Bible arm and for the Turkish H2b variants; the scale arms use BPE only." |
| D11 | app_design_models:36–37; B_languages:245; E_reproducibility:30 | BPE vocabulary 4,096, 1.45M params | Tok Pisin saturates at 3,419 (covariates.csv; results/bible/tpi meta.json: vocab 3419, params 1,362,048) | minor (undisclosed) | add "(3,419 for Tok Pisin, whose training text saturates the vocabulary; 1.36M parameters)" |
| D12 | app_design_models:24–25; app_design_analysis:167–168 | "about 10 million parameters" | os-5mb meta.json: 12,649,600 total; 9.86M non-embedding | minor | "about 10 million non-embedding parameters (12.6M with the 8,192 BPE embeddings)" |
| D13 | app_design_models:50–52; :44 | scale lr/batch "chosen after registration by a check…"; "verses (or documents)" | DEVIATIONS: check ran after freeze commit, before tag push; winner lr 1e-3, batch 32 (= scale.yaml). Scale items are sentences | stale | "learning rate 10⁻³ and batch 32, chosen by the registered variant-blind check on raw UN English at 50 MB (dev documents only)"; "verses (or sentences)" |
| D14 | app_design_analysis:211–212 | synthetic arm "about 20 languages, prioritizing verb-final and agglutinative ones" | post-tag DEVIATIONS: 20 languages in 4 cells (SOV+aggl 6, SOV+other 4, non-SOV+aggl 4, SVO+other 6) | stale | "…for 20 languages in four word-order × morphology cells (see prereg/DEVIATIONS.md)" |
| D15 | app_design_data:91; C_data:40; C_counterfactuals:13–14 | Arabic romanization tbd; code-hash tbd | scheme `scdg-arabic-latin-v1` (arabic_translit.py:42), lossless round-trip on all 6,823 units (data/bible/README.md); code commit at tag = `3c66f094` | fill | drop the losslessness tbd, name the scheme, fill the hash |

## 3. Data, counterfactual, language and naturalness appendices; tables

| # | Where | Paper says | Source says | Sev. | Fix |
|---|---|---|---|---|---|
| T1 | tables/cf_examples.tex | `eng-cf-postpositions`, `relcl_pre`, `hin-cf-svo/vso/prepositions/relcl_post` labelled "conf."; no xov or flexive rows | export.py:41–43 makes all six exploratory; regenerating `make_tables.py` gives "expl." and adds `eng-cf-xov` and `tur-cf-flexive` rows | stale | rerun `make tables`; also map `sov_case_pron` to "pred. 3" in make_tables.py:165 |
| T2 | tables/languages.tex | 9 covariate cells (por, cmn, arb, heb, ibo, quy tokens/verse; ind, jav bytes) | current covariates.csv differs by 0.1 / 1 | stale | rerun `make tables` |
| T3 | B_languages:241 and languages table | Esperanto family shows "Artificial Language"; caption "18 Glottolog families" | features_coded.csv family "Artificial Language"; make_tables.py:44 only maps "Constructed" | minor | add `"Artificial Language": "constructed"` to FAMILY; caption "18 families (17 without Esperanto)" |
| T4 | C_counterfactuals:214–215 | parser-check tbd (UPOS/UAS/LAS, agreement) | results/counterfactual/ud_parser_check.md (run 50716048187) has them | stale | "On gold tokens, Stanza reaches UPOS 96.8%, UAS 90.9% and LAS 88.3% on English EWT dev and 97.9%, 95.7% and 92.9% on Hindi HDTB dev. Agreement on changed sentences: SOV 73.9%, verb-final 70.2%, VSO 83.0%, adposition + relative clause 77.0%, consistently head-final 64.8%, Hindi SVO 63.6% and VSO 67.6% (hence exploratory), Hindi adposition + relative clause 80.1%, case, gender and pro-drop 82–97%." Keep tbd only for the H1b hand check |
| T5 | C_counterfactuals:201–202 (coverage table) | "Case 51%"; Hindi pro-drop "19%" | 51% is nouns-only `case` (exploratory); confirmatory `case_pron` changes 68.4%; pro-drop 19.7% | wrong | "Case, nouns only 51%", add "Case with pronouns 68%", and "20%" |
| T6 | C_counterfactuals:35–55 (tab:transforms) | no `tur-cf-flexive`, no parse-noise control; xov listed as UN only | flexive is the registered H2b secondary; `eng-cf-parsenoise` is the H1b control (21.5% share); expected_runs.yaml:31 also builds xov in the Bible arm | wrong (omission) | add rows "Flexive fusionalize (tur, H2b secondary; exploratory if not lossless)" and "Parse noise (UN eng, H1b control, two sibling constituents swapped in ~21% of sentences)" |
| T7 | C_counterfactuals:175–176 | Turkish parser-accuracy tbd | counterfactual/README.md:203–209 has IMST/BOUN numbers | stale | fill from README (UPOS on nouns/verbs 97.1% IMST, 86.9% BOUN; features 92.8% / 81.9%; same fused form 83.1% / 76.2%; Bible coverage nouns 89.9%, finite verbs 95.1%). Note README's "5,909 train verses" predates the Zulu drop (5,891): rerun before quoting that count |
| T8 | C_counterfactuals:6–7 | Stanza English model = EWT | parse.py:70–75 pins no package, so it is whatever Stanza 1.15.1 defaults to (likely the "combined" English package) | unverifiable | check `resources.json` on a runner; if combined: "for English, the default package trained on combined English UD treebanks including EWT" |
| T9 | C_counterfactuals:117–118 | gender invariance "attested as masculine at least 25%" | counterfactual/README.md:103–104 also needs ≥2 masculine tags | minor | append ", with at least two masculine tags" |
| T10 | C_data:36–38 | every Arabic character maps to exactly one Latin letter | arabic_translit.py maps punctuation/digits to ASCII, other chars pass through | minor | "each Arabic letter and mark maps to exactly one Latin letter (punctuation and digits to their ASCII forms)" |
| T11 | G_naturalness:7 | "held-out verses and 1,000 training verses are scored" | results/naturalness summaries score the 259 dev verses; `bpb_test` empty | wrong | "Each language's 259 development verses and 1,000 training verses are scored (test verses after the tag)" |
| T12 | G_naturalness:35–36 | naturalness gap is a `\result` | naturalness.csv already has `gap_bpb` for 47 languages (range −0.37 Tagalog to +0.33 Greek) | stale | state the range with path; keep the correlation as a result |
| T13 | B_languages:298–299; C_data:122–123 | only azj←azb explained | selection.csv also has quy←quh (South Bolivian), gug←gui, ipk←esk | minor | add one sentence naming the three |
| T14 | B_languages:266–267; data_sources | "verify" rows; only zul shows verify | selection.csv marks fin and kor "(verify)" too; release/CHECKLIST.md:7 lists both as unconfirmed | minor | "Zulu, Finnish and Korean licenses are being confirmed" |
| T15 | C_data:105; C_data:121–122 | OpenSubtitles "632,706 rows"; MultiBLiMP "21 for Bengali" | no manifest / count committed | unverifiable | commit the manifest or cite the PR |

## 4. Reproducibility, baselines, checklist, limitations, statements

| # | Where | Paper says | Source says | Sev. | Fix |
|---|---|---|---|---|---|
| R1 | E_reproducibility:86 | "PyTorch (CPU) for every reported run" | os-5mb meta.json: `device: mps`, arm64 (Mac Mini GPU) | wrong | "PyTorch for every reported run (CPU on hosted runners, MPS on the Mac Mini)" |
| R2 | E_reproducibility:78–80 | Mac Mini used for UN 500 MB, H1b 500 MB and capacity arm | scripts/mac/README.md:3: the Mac runs every ~10M-parameter run; os-5mb ran there | wrong | "the scale arms (UN, OpenSubtitles, H1b) and the capacity arm use an Apple M2 Mac Mini with 16 GB" |
| R3 | E_reproducibility:75–76 | capacity arm "SOV and identity … at 50 MB" | prereg §5 H1b: verb-final vs identity at 500 MB (50 MB if Mac time short), 1–3 seeds; app_design_analysis:189 agrees | wrong | "verb-final and identity UN English with an approximately 40M-parameter model at 500 MB (50 MB if Mac Mini time runs short; secondary, compute permitting)" |
| R4 | E_reproducibility:80–83 | step 0.30 s BPE / 0.77 s byte; 28 / 57 min / 2.7 h; ~270 runner-hours | committed curves: median step 0.16 s BPE, 0.51 s byte; BPE run ≈21 min; byte 40–70 min (Latin/Cyrillic/Greek), 1.5–2.4 h Hindi; 156 BPE runs = 54 h, 30 byte = 32.5 h. README.md:94 says ~300 CPU-hours | stale | replace with measured values; reconcile the total with README |
| R5 | F_baselines:118–121 | dev-book n-gram numbers (517/365/350/359, ρ=0.53) | not in results/; they match DEVIATIONS (PR 45). Test-book values now committed (byte 459.6 vs 320.3 Uyghur scripts; char 306.7 vs 315.6; byte–char ρ 0.51 over 52 units) | unverifiable | cite "(PR 45; prereg/DEVIATIONS.md)" or switch to test values |
| R6 | H_additional_results:32; app_limitations:114–116 | "3M and 30M scale check" | prereg and mac_queue.toml register only a 30M check; no config for 3M | stale | "30M scale check" |
| R7 | F_baselines:130–131 | "the scorer refuses to score test books unless the tag exists" | only scripts/ngram_baseline.py:59 and the workflow check; `python -m scdg.ngram` does not | minor | "The baseline script (scripts/ngram_baseline.py) refuses …" |
| R8 | E_reproducibility:33, :64–65 | "BPE 4,096 with byte fallback" | tokenizers.py builds byte-level BPE (ByteLevel pre-tokenizer), not `byte_fallback`. Prereg §3 uses the same wrong phrase | minor | "byte-level BPE 4,096"; "Working on UTF-8 bytes guarantees every string can be encoded" |
| R9 | E_reproducibility:55–57 | trainer refuses any over-long verse | Bible arms only; scale.yaml `allow_truncation: true`, 512 cut + sliding-window scoring | minor | "In the Bible arms the trainer refuses…; the scale arms cut the few over-long items at 512 tokens and score them by sliding window" |
| R10 | E_reproducibility:91–93 | train-matrix "commits the per-run metrics" | train-matrix uploads artifacts; collect-results.yml commits them | minor | "…uploads per-run metrics, which collect-results.yml commits to results/" |
| R11 | E_reproducibility:46–50; checklist Q7 | "Every configuration runs 3 seeds" | Llama arm and 500 MB tier: seed 0 only | minor | add "except the exploratory robustness arms and, for now, the 500 MB tier (1 seed)" |
| R12 | F_neurips_checklist:85–86 | meta.json records elapsed time | `elapsed_s` is in curve.jsonl | minor | "meta.json records backend and device, and curve.jsonl the elapsed time" |
| R13 | F_neurips_checklist:57–58 | "released SHA-256 manifests" | manifests are written to git-ignored data/processed/, none released | unverifiable | commit them under release/ or reword to "record SHA-256 manifests of every split" |
| R14 | F_neurips_checklist:67 | authornote "fill tbd in tab:hparams" | tab:hparams has no tbd left | stale | delete the note |
| R15 | 10_statements (weights paragraph) | "Trained model weights are released on Hugging Face" | release/LICENSES.md:40: weights for 36 languages only (13 metrics-only, 1 pending); upload not done (CHECKLIST.md:17) | wrong (overclaims) | "…released on Hugging Face \tbd{link} where the training text's license permits; ND, NC and unlicensed sources are released as metrics only" |
| R16 | app_limitations:134 | "70.1% for English SOV with case marking" | 70.1% is `sov_case_pron`; plain `sov_case` is 69.8% | minor | "…SOV with case on nouns and pronouns (sov_case_pron)" |
| R17 | H_additional_results:41–42; app_limitations:123–126 | "five coding sensitivity refits" | prereg registers three (creoles, Syriac, Burmese); the two alignment recodings are exploratory | minor | "three registered coding sensitivity refits (and two exploratory alignment recodings)" |
| R18 | app_limitations:94–96 | "oldest SOV text is from 1961 (Korean)" | Burmese and Zulu have no year in selection.csv | minor | add "among dated editions" |

## 5. Citations (related work)

| # | Where | Paper says | Source says | Sev. | Fix |
|---|---|---|---|---|---|
| C1 | 02_related_work:11; app_related:27–28, 38–39 | Gerz et al. 2018 as a "compression study on parallel text" | Gerz et al. trained n-gram and neural LMs on comparable, not parallel, Wikipedia text (aclanthology.org/D18-1029) | wrong | main: "Language-model and compression studies across many languages \citep{gerz2018relation,koplenig2023large} establish…"; app: "on comparable (not parallel) Wikipedia text in 50 languages"; "difficulty varies across languages" |
| C2 | app_related:87–88 | Clark et al. 2023: real orders more uniform than reversals | abstract: "Among SVO languages, real word orders consistently show more information uniformity than reverse orders" (aclanthology.org/2023.tacl-1.59) | minor | add "among SVO languages" (also in SCOOP-CHECK text B) |
| C3 | 02_related_work:30–31 | White & Cotterell and Deng & Steinert-Threlkeld "vary one feature" | Deng & Steinert-Threlkeld cross several features in 96 synthetic languages (arXiv 2610.22468) | minor | "\citet{white2021examining} vary one feature at a time in fully synthetic languages, and \citet{deng2026parallels} cross several features in 96 of them." |
| C4 | app_related:136–139 | Deng: "grammar-engineering toolkit … alignment pairings more easily" | abstract names "computational grammars"; models match typology for basic clause configurations but diverge on complement systems and action nominals, and learn some unattested combinations | minor | use the abstract's wording, including the divergences |
| C5 | app_related:9 | Mielke 2019: "62 languages from 13 families" | 13 families is for all 69 languages | trivial | "106 Bible translations in 62 languages (69 languages from 13 families counting Europarl)" |
| C6 | 02_related_work:28; app_related:120–123 | Xu et al. TACL 2026 wording | SCOOP-CHECK text A (agreed rewrite) not yet applied | stale | apply SCOOP-CHECK text A |

Hahn et al. 2020 (PNAS) could not be loaded; its figures were not checked against the source.

## 6. Source-side fixes (code and docs, not paper)

These make the repository disagree with the paper and the prereg. The paper is right in each case.

- `src/scdg/ngram.py:22, 225` and `results/README.md:31` call the character 5-gram "exploratory, not registered"; prereg §5 and DEVIATIONS (PR 45) make it the registered refit baseline.
- `src/scdg/analysis/export.py:63–64` comment says H4 predictions 2 and 3 are exploratory; only prediction 2 is.
- `data/bible/README.md:134` and the DEVIATIONS G3 row say 6,853 units; current count is 6,823.
- `data/bible/README.md`: "3.7 MB (Burmese)" (see M2).
- `prereg/README.md` still says "not yet frozen".
- `results/naturalness/bible/naturalness.csv` labels the English reference "fineweb2:eng_Latn"; reference.py:118 uses FineWeb.
- PREREGISTRATION.md §3 line 110 says counterfactual variants run 3 seeds; §5 H4 (line 221) and the paper say 5. The later line governs; log a clarifying row in DEVIATIONS.
- Analysis readiness: H2's primary uses bytes, but only 10 of 50 languages have byte runs so far (30 of 150). H2 cannot be scored until the rest finish.

## Method

Four parallel read-only passes (design and prereg appendices; data, counterfactual and language
appendices with tables regenerated in a scratch copy; reproducibility, baselines and checklist; related
work against cited landing pages), plus a direct pass on sections 00–09. Each finding was traced to a
file and line or a command output; the main-text items (M1–M6, D6) and the parameter and data-size
items (D8, D9, M2, R1) were re-checked by hand on main `3a153fd`.
