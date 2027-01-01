# Decision log

Decisions that shaped the study, in date order (UTC), with who made them. "Author" means a decision by the first
author; "default" means a reasonable call made while the author was away, which the author can revisit. Changes to
the registered plan after the `prereg-v1` tag are also in [`prereg/DEVIATIONS.md`](../prereg/DEVIATIONS.md), which
is authoritative for those. Negative results are in [`NEGATIVE_RESULTS.md`](NEGATIVE_RESULTS.md).

## 20 December 2026: set-up

| Decision | By | Notes |
|---|---|---|
| Public repository, auto-merge on; PRs merge once CI is green without waiting for the author | Author | Ruleset `main-ci` requires the `test` check |
| Paper is an arXiv preprint first, NeurIPS 2027 later | Author | Named authors in the arXiv build; `neurips.tex` gives an anonymous 9-page layout |
| Up to 15 concurrent GitHub-hosted runners | Author | In practice the account gave this repository about 8 |
| Mac Mini dedicated to the project, at full capacity; other projects' runners on it stopped | Author | Self-hosted labels `self-hosted, mac-mini, scdg` |
| Smallest effect of interest 5% (±0.070 log2 bits) for all equivalence tests | Author | |
| 8 languages without an openly licensed Bible swapped permanently (not dropped) | Author | `data/bible/README.md` |
| Extra scale-arm languages come from OpenSubtitles (English pivot, 10 languages) | Author | Secondary to G2; never pooled with UN |
| G2 = UN six-way only (content-identical, 5 vs 500 MB) | Default | |
| Hindi gender removal exploratory (it loses information) | Default | |
| Timestamp by git tag only, no OSF registration | Default | |
| Self-host the synthetic generator rather than a paid API; NVIDIA free tier for the bake-off only | Default | NVIDIA trial terms forbid distributing outputs |
| Weights released under the licence tier of the training text; training text never redistributed | Default | `release/LICENSES.md` |
| No cloud GPU rental; scale arm on hosted runners and the Mac Mini | Author | Later relaxed for Colab, see 22 December |

## 21 December 2026: design review and freeze

| Decision | By | Notes |
|---|---|---|
| Adopt review round 1 (`paper/REVIEW.md`): headline becomes the causal scale counterfactual H1b, the 50-language arm is a descriptive backdrop; add n-gram baseline, H2b, positive control, 40M capacity arm | Default, from review | prereg PR 30 |
| Adopt review round 2 (`paper/REVIEW2.md`): H1b primary is verb-final (X-O-V), graded shuffle control, parse-noise control, 70% parser-agreement bar, IUT for H3 | Default, from review | prereg PR 87 |
| Frozen Bible recipe from the pilot sweep: 4 layers × 128, lr 2e-3, wd 0.3, dropout 0.2, batch 32, 40 epochs, PyTorch | Pilot rule | PR 106/107 |
| Scale recipe: lr 1e-3, batch 32 (registered check on UN 50 MB dev); 10 epochs at 5/50 MB, 2 at 500 MB | Pilot rule | DEVIATIONS 2026-12-21 |
| Tag `prereg-v1` at the freeze without another author review | Author | Commit `3c66f094`, 14:22 UTC |
| UN 500 MB runs one seed for now, more seeds later | Author | |
| Keep UN scale runs on GitHub-hosted runners | Author | `release/CHECKLIST.md` item 6 |
| Bot-opened results PRs may approve their own parked CI and merge | Author | PR 132 |
| Linguist co-author: Sovesh Mohapatra (University of Pennsylvania); he wrote one review answer set and reviewed a model's answers for the other; the paper says a linguist reviewed all coding and transforms | Author | |
| arXiv endorsement for cs.CL available | Author | |

## 22 December 2026: first results

| Decision | By | Notes |
|---|---|---|
| Paper title: "Same Content, Different Grammar: What Grammar Costs Small Language Models When Content Is Held Fixed" | Author | Replaced Jan 1 2027 |
| Paper title (Jan 1 2027): "Content Outweighs Grammar in 50-Language Small-Model Training"; project and repository keep the name "Same Content, Different Grammar" | Author | ACL ARR submission |
| Reframe: confirmatory verdicts first; exploratory content-share and translation-fingerprint findings labelled as such in abstract and introduction | Default, from review | PR 171 |
| Prioritise the Bible arm over UN 5/50 MB on hosted runners for a first draft; UN 500 MB keeps running | Default | |
| G3 failed (0.405), so the registered synthetic corpus is required | Registered rule | |
| Generate the synthetic corpus on the author's Google Colab units (overrides "no Colab" for this) | Author | Gemma 4 26B-A4B on vLLM; DEVIATIONS rows for host, names and seed count |
| Synthetic names chosen by the model in each language (Wikidata throttled) | Default | PR 205, DEVIATIONS |
| Synthetic seeds raised 1,500 → 4,500 to approach one New Testament per language | Default | PR 207, DEVIATIONS |
| Train the synthetic arm on hosted runners, plus a synthetic counterfactual arm (155 runs) | Default, author asked for "as complete as you can" | PR 200 |
| Hard deadline for all runs and the paper: 3 January 2027; leftover Colab units may be used for training | Author | PR 210 adds a Colab arm runner |
| Mac Mini available to the project through about 1 January; clean up data and checkpoints after each arm and push results | Author | |
| Keep every negative result in the paper and the repository, and keep everything needed to continue the work in the repository or the handoff bundle | Author | This log, `NEGATIVE_RESULTS.md`, `HANDOFF.md`, paper appendix "Negative, null and inconclusive results" |

## 23–31 December 2026: closing the runs and the paper

| Decision | By | Notes |
|---|---|---|
| UN 50 MB: H1b core keeps seeds 0–2; every other 50 MB run trains seed 0 first, seeds 1–2 only if capacity allows | Default | DEVIATIONS 2026-12-23; hosted capacity measured at about 6 concurrent jobs, not 15 |
| Synthetic corpus: "Use as much as is. Don't worry about the registration." Length checks dropped to maximize the corpus | Author (23 Dec) | Logged as a deviation |
| Colab units exhausted; stop the synthetic corpus at what is on Drive (42,076 documents, no Esperanto); no `synth-corpus-v1` release and no synthetic training | Author (23 Dec) | Finishing it later would cost about $15 on Bedrock; every Bible verdict stays provisional |
| Freed hosted time goes to UN 50 MB seeds 1–2; Mac Mini runs OpenSubtitles 5/15 MB, then the 40M capacity arm | Default | All complete by 28 Dec |
| Use renewed Colab units for the synthetic corpus when they appear | Author (31 Dec) | None had appeared on 31 Dec; that work is paused |
| UN 500 MB runs stalled after the chained-restart limit of 8 was hit on 26 Dec; restarted from their checkpoints on 31 Dec | Default | Training thread; limit to be raised |
| Finalize the paper from every finished result (`\draftfalse`, fixed date 31 Dec 2026); H1b and G2 carry state text until the 500 MB runs land, then regenerate automatically | Author asked "wrap up the paper"; details default | PR 325 |
| H1b slope model restricted to sizes where both variant and identity exist (bug fix, not a test change) | Default | PR 325; the old model gave −0.041 per doubling from an identity-only 500 MB tier |
| Report the UN parse-noise control beside H1b in the main text, because it costs as much as verb-final order | Default | Exploratory comparison; the control itself is registered |

## 1 January 2027: last runs and the collaborator package

| Decision | By | Notes |
|---|---|---|
| Chained-restart limit raised to 20 and 48 GB swap added for 500 MB arms; every UN 500 MB seed-0 run finished on 1 Jan | Default | PR 324; results PRs through 335 |
| H1b and G2 read from the final build (1 Jan 16:03 UTC): H1b supported at all three sizes; G2 fails provisionally on one seed (ρ 0.771) | Registered rules | The G2 paragraph says the failure is one near-tie swap and that 50 vs 500 MB agree exactly |
| Collaborator zip: open-licence Bible text plus rebuild scripts; no ND/NC Bibles and no OpenSubtitles text | Author (1 Jan, decision card) | `scripts/handoff/build_collaborator_package.py`; weights and UN text in a second zip built on the Mac Mini |
