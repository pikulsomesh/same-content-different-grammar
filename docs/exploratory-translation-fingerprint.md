# The verse-level fingerprint belongs to the translation, not the language (exploratory)

> **Exploratory, not registered, and not a gate computation.** Provisional Bible-arm results on main at
> `e65ccfd` (Dec 22, 2026): BPE runs for the 50 languages (3 seeds each), the two same-text script controls
> (`uig-latn`, `arb-latn`, 3 seeds), the G3 second translations in `results/bible-xt` (eng, spa, hin, tam with
> 3 seeds; vie with 1), and the committed char 5-gram fits (`results/bible-ngram-char`, all 8 G3 second
> translations). No training. Numbers come from
> `python scripts/translation_fingerprint_probe.py --figure paper/figures` (about 2 s, CPU only). Figure:
> `paper/figures/fig_translation_fingerprint.{pdf,png}`. Loading and the interaction helper are shared with
> `scripts/content_share_probe.py` (see `docs/exploratory-content-share.md`). G3 itself is computed only by the
> registered pipeline; nothing here replaces it.

## Question

`docs/exploratory-content-share.md` splits per-verse cost (log2 bits, language x verse) into 86% verse
(content), 3% language and 11% interaction. The interaction is each text's own pattern of which verses are
harder or easier than the content predicts. Is that pattern a property of the **language** (its grammar,
morphology, script) or of the **translation** (the translator's choices for this particular text)?

## Method

For text *t* and verse *v*, *y[t, v]* is log2 bits at the final checkpoint, averaged over seeds. The
**fingerprint** is *f[t, v] = y[t, v] − mean_v y[t] − (c[v] − mean c)*, where *c[v]* is the mean over the 50
main languages of *y[l, v]*, leaving out the language(s) being compared. The fingerprint correlation of two
texts is the Pearson correlation of their fingerprints over the 673 test verses. Three kinds of pair:

1. **Same translation, other script**: uig vs uig-latn, arb vs arb-latn (lossless transliteration).
2. **Same language, other translation**: each G3 second translation vs that language's main translation.
3. **Other languages**: all 1,225 pairs of the 50 main languages.

Noise ceiling: the reliability of each 3-seed fingerprint (mean correlation of single-seed fingerprints,
Spearman-Brown to 3 seeds). CIs: 90% verse bootstrap, 1,000 resamples. Under a simple shared-plus-unique model
(*f_a = common + unique_a*, equal variances), the correlation equals the share of fingerprint variance that the
two texts have in common.

## Results (BPE, 50 languages, 673 verses)

| Pair | r [90% CI] | other languages closer to the main text |
|---|---|---|
| uig vs uig-latn (same text) | **0.95** [0.94, 0.96] | 0 |
| arb vs arb-latn (same text) | **0.92** [0.90, 0.93] | 0 |
| spa: Reina Valera 1909 vs main | 0.23 [0.15, 0.32] | 6 (nearest por 0.30, ell 0.30) |
| hin: IRV 2019 vs main | 0.15 [0.08, 0.21] | 1 (ben 0.18) |
| tam: IRV 2019 vs main | 0.10 [0.02, 0.19] | 7 (ben 0.22, mal 0.21) |
| eng: World English Bible vs main | 0.08 [0.00, 0.16] | 10 (hau 0.13) |
| vie: 1934 vs main (1 seed) | 0.04 [−0.03, 0.10] | 16 (heb 0.22, pes 0.21) |
| other-language pairs (n = 1,225) | median 0.02, 90% range [−0.12, 0.19], max 0.40 | |

1. **The fingerprint is real, not seed noise.** Reliability of the 3-seed fingerprint is median 0.98 (min
   0.97) across the 50 languages, so the noise ceiling on any correlation is about 0.98. The same text in
   another script reaches 0.92–0.95 (0.93–0.96 after disattenuation): changing the script barely moves it.
2. **A second translation of the same language shares almost none of it.** The five second translations
   correlate 0.04–0.23 with the main translation (disattenuated, the same). On the shared-plus-unique reading,
   only 4–23% of a text's verse-level fingerprint belongs to its language; the rest belongs to the translation.
   They sit at the 57th–97th percentile of unrelated-language pairs, and in 4 of 5 cases between 6 and 16 other
   languages are closer to the main translation than its own language's second translation is. Hindi (1
   closer, Bengali) is the exception.
3. **It is in the text, not the network.** The char 5-gram baseline gives the same picture on all 8 G3
   languages: script controls 0.98 and 1.00; second translations 0.06–0.29 (spa 0.29, hin 0.21, cmn 0.20, swh
   0.18, tam 0.15, eng 0.07, ind 0.07, vie 0.06); other-language median 0.02. Even the per-verse *length* in
   bytes has a translation-specific pattern: the same fingerprint computed on log2 bytes gives 0.06–0.43 for
   second translations (other-language median 0.02).
4. **The main shared axis is translation style.** The first SVD component of the 50 x 673 interaction holds
   11.1% of it. Language scores on it correlate |r| = 0.59 with formal/literal vs meaning-based style
   (`data/bible/selection.csv`; 20 formal or literal, 30 meaning-based). Formal end: epo, fra, ell, spa, fin,
   hun; meaning-based end: heb, ind, jav, pes, tpi, ipk. On the char 5-gram the same axis holds 12.6% at
   |r| = 0.57.

## Caveats

- Seven of the eight G3 pairs differ in style as well as translator (the second translation is formal or
  literal where the main one is meaning-based, or the reverse for cmn). Indonesian is the one same-style pair
  (both meaning-based) and is still low (char 5-gram 0.07), so a style change is not needed for the
  fingerprint to differ, but 8 pairs cannot separate style from translator.
- The second translation of vie has 1 seed, so its noise ceiling is not estimated (its main text's
  reliability is 0.98). Its r is the lowest, consistent with the others.
- The other-language comparison mixes related and unrelated languages; the closest real pairs (up to 0.40)
  are mostly translations of similar style, not close relatives. This probe does not test genealogy.
- Fingerprints are computed against a content reference from the same 50 translations; a different language
  sample would shift the reference slightly. Leaving the compared languages out of it guards against the
  obvious self-inclusion bias.
- Exploratory and descriptive: no correction for multiple comparisons, no registered prediction.

## What it means for the paper

- It is direct verse-level evidence for the translation-noise story behind G3: within the 11% of per-verse
  variance that is not shared content or language level, the language explains little and the particular
  translation explains most. A "language effect" estimated from one translation per language carries this
  translator component.
- It sharpens what "content-parallel" means for the Bible arm. The shared content is 86% of per-verse
  variance; what is left over is mostly the translator, not the grammar.
- It motivates a synthetic content-identical corpus, in which the translator component is held fixed by
  construction, and it bounds how much of the language x verse interaction any typological account could
  explain.

## Not done yet

- Byte-tokenizer runs: no G3 or script-control runs exist with the byte tokenizer, so the BPE and char 5-gram
  results are the evidence.
- The same check on OpenSubtitles (`os-5mb`, subtitle lines) once it is complete.
- More seeds for `vie__vie1934`.
