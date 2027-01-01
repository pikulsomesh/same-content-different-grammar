# Licenses and attribution, per data source

Checked December 20, 2026. Re-check every row marked *verify* before the camera-ready release.
The machine-readable versions are `release/bible_licenses.csv` (built by `scripts/release/audit_licenses.py`)
and `release/license_overrides.csv` (findings that replace a selection-file license, with evidence).

## What the project publishes

| Artefact | Where | License |
| --- | --- | --- |
| Code | GitHub (this repository) | MIT |
| Metrics: learning curves, per-verse / per-item bits, run records | Hugging Face dataset `scdg-results` | CC BY 4.0 (numbers and standard verse references only, no source text) |
| N-gram baselines | counts only, no model file | metrics only |
| Model weights + tokenizer | Hugging Face model repo `scdg-<arm>-<lang>`, one per arm × language | Follows the training text, see the rule below |
| Training text | **Not redistributed**, except the UN slices (release `data-un-v1`). Scripts rebuild every text from its source at a pinned version | The source's own license |
| Synthetic corpus (Phase 2, only if the gate calls for it) | Hugging Face dataset | Compatible with the generator's license (Apache 2.0 expected) |

**Weights rule.** A BPE (byte-pair encoding) tokenizer's vocabulary and a model's weights are learned from
the text, so we treat them as possibly derived from it:

- public domain, CC BY, or attribution-only terms → weights under **CC BY 4.0**, with the source credited in the model card;
- CC BY-SA → weights under **CC BY-SA 4.0** (ShareAlike, the conservative reading);
- CC BY-ND, any NonCommercial license, or no license → **metrics only**. Whether trained weights are "adapted
  material" under a NoDerivatives clause is legally unsettled, so we do not test it. These runs are fully
  reproducible from the scripts;
- license not yet confirmed → weights wait (`weights-pending`); metrics are published.

GitHub Actions artifacts on a public repository can be downloaded by anyone signed in, so the training
workflow uploads weights artifacts only for languages whose row says `weights+metrics`.

## Bible arm (50 languages)

Selection: `data/bible/selection.csv`. 43 texts come from the BibleNLP eBible corpus
([BibleNLP/ebible](https://github.com/BibleNLP/ebible), pinned at `2bde52b`), each under its own license
(`metadata/licences.tsv`; the corpus README says use "is subject to the license terms of the original
source"). 7 come from the Christodoulopoulos & Steedman (2015) multilingual Bible corpus.

| Release tier | Languages |
| --- | --- |
| **weights + metrics** (36) | `eng`, `deu`, `spa`, `por`, `fra`, `rus`, `pol`, `ell`, `hin`, `ben`, `ory`, `pes`, `tam`, `tel`, `mal`, `uig`, `fin`, `hun`, `jpn`, `kor`, `cmn`, `mya`, `vie`, `ind`, `tgl`, `plt`, `mri`, `arb`, `heb`, `hau`, `swh`, `yor`, `ibo`, `hat`, `luo`, `epo` |
| **metrics only** (13) | `urd`, `tur` (CC BY-ND), `azj`, `tha`, `jav`, `amh`, `aii`, `som`, `quy`, `gug`, `tpi`, `quc`, `ipk` (all CC BY-NC-ND or NonCommercial terms) |
| **weights pending** (0) | none (`zul`: owner cleared it for sharing with credit on 2027-01-01; edition still unidentified) |

Every eBible selection was cross-checked against `licences.tsv`: all 42 that appear there agree with the
selection file (`cmn-cu89s`, Chinese Union Version 1919, is not listed and is public domain by age).
Findings that override the selection file (`release/license_overrides.csv`):

| Lang | Finding | Evidence | Status |
| --- | --- | --- | --- |
| `fin` | Public domain | [Bible Gateway lists Raamattu 1933/38 as Public Domain](https://www.biblegateway.com/versions/Raamattu-1933-1938/); hosted openly by [Project Runeberg](https://www.runeberg.org/raamattu/) | *verify* with the Finnish Bible Society |
| `kor` | Economic rights expired Dec 2011; free use with the credit line 성경전서 개역한글의 저작권은 대한성서공회에 있습니다 | Korean Bible Society answer, quoted [here](https://community.logos.com/discussion/comment/614350) | *verify* on bskorea.or.kr; the model card carries the credit line |
| `amh` | © 1962, 2003 United Bible Societies; non-commercial use with notice, commercial use needs permission | [eBible copyright page](https://ebible.org/amh/copyright.htm) | treated as NonCommercial → metrics only |

**Attribution in the paper and cards:** name each translation, its copyright holder and license
(the per-language table in the paper appendix is generated from `release/bible_licenses.csv`), and credit
eBible.org and BibleNLP. Most CC BY-SA texts are © Biblica, Inc.

## UN Parallel Corpus (scale arm)

United Nations Parallel Corpus v1.0. Terms: free to use; acknowledge the United Nations as the source and
cite Ziemski, Junczys-Dowmunt & Pouliquen (LREC 2016). No registration. Weights: CC BY 4.0 with that
acknowledgement in the card. Text: the slices the models were trained on are published as GitHub release
`data-un-v1` with the same acknowledgement (owner's decision, 1 Jan 2027).

## OpenSubtitles via OPUS (extra scale-arm languages)

[OPUS OpenSubtitles v2018](https://opus.nlpl.eu/OpenSubtitles/en&/v2018/OpenSubtitles) states no license; it
says "We do not own any of the text from which the data has been extracted", asks users to "add a link to
http://www.opensubtitles.org/ to your website and to your reports and publications produced with the data",
and to cite Lison & Tiedemann (LREC 2016). The Hugging Face mirror lists the license as "unknown".
**Metrics only; no weights; no text.** The paper and the results card must link http://www.opensubtitles.org/.
The project owner reads the corpus as ODC-BY (attribution) and cleared weights for release (1 Jan 2027), but no
OpenSubtitles weights were kept when the runs trained, and the owner chose not to retrain them, so this arm stays
metrics only in practice. The text is still not redistributed.

## Evaluation sets (evaluation only, never training)

| Set | License | Constraint |
| --- | --- | --- |
| FLORES+ (successor of FLORES-200) | CC BY-SA 4.0 | Gated; the card asks not to re-host it where crawlers reach it and to keep it out of training data. Never commit or upload prepared files; release per-sentence scores by sentence id only |
| Belebele | CC BY-SA 4.0 | Built on FLORES passages: same caution |
| Crossmodal-3600 (XM3600) | CC BY 4.0 (Google LLC) | Cite |
| MASSIVE 1.1 | CC BY 4.0 (Amazon) | Cite |
| MultiBLiMP 1.0 | CC BY 4.0 | Cite |

Source of this table: `data/eval/README.md`.

## Typology features

WALS, Grambank and Glottolog (CC BY 4.0), the byte-premium table (MIT), URIEL via lang2vec (no license
stated; cite Littell et al. 2017). Details and pinned versions: `typology/SOURCES.md`. The released feature
table is CC BY 4.0 with these credits.

## Synthetic corpus (Phase 2, conditional)

Generator candidates (Gemma 4, Qwen 3.5, Apertus 1.5) are Apache 2.0; Apertus also has an Acceptable Use
Policy. The NVIDIA build.nvidia.com free-tier trial terms allow only internal testing and evaluation and
forbid distributing generated content, so **that tier may be used for the bake-off but not for the released
corpus**. Bedrock or self-hosted generation is needed for released text. Card template:
`release/cards/dataset_card_synthetic.md`.

## Claude

Claude was used for coding, writing help, judging and evaluation scoring. No Claude output is in any
training text, in the synthetic corpus, or in any released dataset.
