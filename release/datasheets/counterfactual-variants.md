# Datasheet: Counterfactual grammar variants

Code: `src/scdg/counterfactual/` · Docs: `counterfactual/README.md`, `counterfactual/RQ4.md` ·
Build: `python -m scdg.counterfactual.parse` then `python -m scdg.counterfactual.build` (runners or Mac Mini;
`scripts/launch/build_cf.sh` builds English, Hindi and Turkish) · Arms: `bible-cf`, UN `eng-cf-*`, RQ4

## Motivation

Correlations across 50 natural languages cannot separate one grammatical feature from the others it travels
with. Each variant rewrites one base corpus so that **one** typological feature changes and the content does
not; the learning curve of a variant minus that of its control estimates the feature's causal effect
(hypotheses H2b, H4; RQ3, RQ4). These texts are deliberately *not natural languages*.

## Composition

- **Bases.** The English, Hindi and Turkish Bible texts of the main sample (`eng`, `hin`, `tur`), the
  Vietnamese text for `vie-cf-notone`, and the English side of the UN slices for H1b and the positive control.
- **Instances and splits.** Exactly the base's units and split files: `test.txt` and `test_ids.txt` are copied,
  so line *i* is still the same verse; only the text inside each line changes.
- **Control.** For every parsed variant the control is `<lang>-cf-identity` (parsed and re-rendered with no
  change), not the raw source, so pipeline artifacts are shared by both sides. `vie-cf-notone` (no parse) uses `vie`.
- **Variants.**

  | Base | Variants (directory suffix after `-cf-`) | Feature |
  | --- | --- | --- |
  | English Bible | `sov`, `vso` | core argument order (S, O, V blocks only) |
  | | `postpositions`, `relcl_pre`, `head_final` | adposition / relative-clause order |
  | | `case`, `case_pron` (confirmatory for H4), `sov_case`, `vso_case`, `sov_case_pron` | case marking, and its 2 × 2 with order |
  | | `gender_add` | artificial grammatical gender (hash-assigned classes) |
  | | `prodrop` | maximal subject pro-drop (an upper bound, not natural pro-drop) |
  | | `consistent_head_final` | RQ4's fixed stack (`sov` + `head_final` + `case_pron`) |
  | | `xov` | verb-final order, X-O-V (H1b primary) |
  | Hindi Bible | `svo`, `vso`, `prepositions`, `relcl_post` (weak: ~2% of sentences), `head_initial` | order |
  | | `gender_remove`, `prodrop` | gender, pro-drop |
  | | `romanize` (ISO 15919 letters), `ipa` (approximate broad phonemic) | writing system |
  | Turkish Bible | `fusionalize` (H2b) | morphological type: suffix chains → one portmanteau ending per feature bundle |
  | | `flexive` (H2b secondary) | as `fusionalize`, with three inflection classes |
  | Vietnamese Bible | `notone` | written tone marks stripped |
  | UN English | `identity`, `xov` (primary), `sov`, `consistent_head_final` | H1b at scale |
  | | `localshuffle`, `_p25`, `_p10` (words shuffled in fixed 3-word windows in all, 25%, 10% of sentences) | graded positive control |
  | | `parsenoise` (one constituent swap in about 21% of sentences) | parse-noise control |

  Exact rules and the label narrowing agreed after linguist review (for example, "core argument order", not
  "SOV English") are in `counterfactual/README.md`; the paper uses those labels.
- **Statistics per variant.** `cf_stats.json` next to each variant: lines changed, bytes, words, and audits
  (for example the Hindi gender-removal residuals).
- **Sensitive content.** As for the base corpora.

## Collection process

No new text is collected. Base text is dependency-parsed with Stanza (Qi et al. 2020): Universal Dependencies
English EWT, Hindi HDTB and Turkish IMST models (Turkish: Stanza 1.15.1). Transforms are deterministic pure
Python over the parse; the same input always gives the same output.

## Preprocessing and validation

- Parser errors propagate into the rewrite. Behaviour on gold treebank trees is measured by
  `scripts/cf_ud_check.py` (English, Hindi) and `scripts/tur_fusion_check.py` (Turkish fusion: IMST nouns 96.7%
  / verbs 98.8% of chains fused; BOUN 93.1% / 86.2%; zero round-trip errors, because a chain is fused only if
  regenerating it reproduces the original letters exactly). Treebanks are used for checks only, never committed.
- The Turkish fusion table is frozen in `_fusion_table.py`; changing it needs a `prereg/DEVIATIONS.md` entry.

## Uses

Intended for estimating single-feature effects within one base language (H2b, H4, RQ3) and for RQ4's
exploratory engineered variant. **Not** evidence about real languages that have the feature, and not to be
presented as natural text in any language. Effects are about this model scale and this content.

## Distribution

Variant text is never uploaded; runners rebuild it from the base text. Licenses follow the base translation
(a rewrite is a derivative): English (`engfbv`, CC BY-SA 4.0) and Hindi (`hincv`, CC BY-SA 4.0) variants may
release weights under CC BY-SA 4.0; **Turkish (`turytc`, CC BY-ND 4.0) variants are metrics only**, both the
fused text and its identity control; Vietnamese follows `vie`; UN variants follow the UN terms (CC BY 4.0
weights, UN acknowledged). `scdg.release.licenses.source_lang` maps every variant to its base so the release
tooling applies this rule automatically. Metrics: CC BY 4.0.

## Maintenance

Maintained by the study author. Transform code is versioned with the repository; each run's `meta.json`
records the git commit that built and trained it.
