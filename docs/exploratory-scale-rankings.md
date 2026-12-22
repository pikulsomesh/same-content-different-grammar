# Do the scale-arm language rankings match the Bible arm? (exploratory, partial)

> **Exploratory, not registered, not a gate computation, and partial.** Registered gate G2 compares UN 5 MB with
> UN 500 MB only; nothing here enters it. Runs on main at `54fb77d` (Dec 22, 2026): OpenSubtitles `os-5mb` BPE
> for 6 of its 10 languages (eng, fra, rus, arb, cmn with 3 seeds; **spa with 1 seed**; tur, pes, hun, fin not
> yet run), UN `un-5mb` for **Arabic only** (3 seeds), and the complete Bible arm (BPE, the 12 neural byte runs,
> char 5-gram, and the G3 second translations). No training was run for this note. Numbers come from
> `python scripts/scale_ranking_probe.py` (about 2 s, CPU, `results/` only); rerun it as runs land.

Outcome, as in the other exploratory notes: mean over held-out items of log2 bits per item (seed-averaged),
lower = easier. Items are content-identical across languages within an arm (Bible verses; subtitle lines aligned
through the English pivot; UN rows), so the means rank languages within an arm. Across arms only rankings and
gaps to English are compared. Intervals are 95% cluster bootstraps over content units (Bible chapters, 370
films, UN documents), drawn independently per arm.

## Summary

1. **There is no ranking agreement to report yet, and none could be established with 6 languages.** OpenSubtitles
   5 MB vs the Bible BPE ranking: Spearman rho = 0.03 on mean log2 bits (−0.09 on mean bits per item, the figure
   in the earlier probe). With 6 languages the exact permutation p is 1.00 (|rho| ≥ 0.83 is needed for p < 0.05),
   so this is an absence of evidence, not evidence of disagreement. Of 15 language pairs, 6 agree, 6 are reversed
   and 3 unresolved (resolved = both arms' bootstrap intervals exclude 0).
2. **The one large Bible-arm gap replicates: Arabic is hardest.** Arabic is last of the six in the Bible arm under
   BPE (+0.22 log2 over English) and the char 5-gram (+0.27), and last on OpenSubtitles (+0.34). On mean bits it
   is fifth on OpenSubtitles, behind Mandarin. Dropping Arabic makes the remaining five anti-correlated
   (rho = −0.70), so the near-zero overall rho is Arabic agreeing and everything else disagreeing.
3. **The other five Bible languages are within about one SESOI of each other.** In the Bible BPE ranking, cmn, spa,
   fra, rus and eng span 0.076 log2 (SESOI 0.070). On OpenSubtitles the same five span 0.31. A ranking of
   near-ties in one corpus is not expected to carry over to another.
4. **English moves with the Bible translation chosen; Mandarin does not.** English is fifth of six in the Bible
   arm with the primary, meaning-based Free Bible Version, but first with the G3 second translation (World English
   Bible, −0.123 log2), which lifts rho to 0.60 (0.66 with the Spanish swap too). English is also first on
   OpenSubtitles. Mandarin is first in the Bible arm under BPE and the char 5-gram with either Chinese translation
   (the meaning-based `cmnfeb` is +0.165 harder under the char 5-gram and still first), but fifth of six on
   OpenSubtitles (+0.31 over English). The Mandarin reversal is the largest and is a corpus difference, not a
   Bible translation choice.
5. **The two arms differ in more than corpus.** Bible: 1.45 M parameters, BPE 4,096, about 0.8 MB of English
   training text, 40 epochs. `os-5mb`: 12.6 M parameters, BPE 8,192, 4.9 MB of English, 10 epochs. Domain
   (scripture vs film dialogue), translation process (one translation per language vs subtitles of mostly English
   films aligned through an English pivot), data size, model size and vocabulary all change at once. This
   comparison cannot say which matters. Registered G2 (UN 5 vs 500 MB, same corpus) isolates data size.
6. **UN: nothing to compare yet.** Only Arabic `un-5mb` has finished (3 seeds; seed SD of the mean 0.004 log2).

## Details (current numbers)

| Language | Bible BPE mean [95% CI] | rank | OS 5 MB mean [95% CI] | rank | Bible − eng | OS − eng |
| --- | --- | --- | --- | --- | --- | --- |
| cmn | 7.648 [7.575, 7.730] | 1 | 5.804 [5.706, 5.899] | 5 | −0.075 | +0.311 |
| spa | 7.650 [7.575, 7.732] | 2 | 5.575 [5.501, 5.637] | 3 | −0.074 | +0.082 |
| fra | 7.681 [7.607, 7.762] | 3 | 5.532 [5.462, 5.591] | 2 | −0.043 | +0.039 |
| rus | 7.711 [7.640, 7.790] | 4 | 5.723 [5.635, 5.804] | 4 | −0.013 | +0.230 |
| eng | 7.724 [7.647, 7.802] | 5 | 5.493 [5.411, 5.561] | 1 | 0 | 0 |
| arb | 7.946 [7.870, 8.029] | 6 | 5.830 [5.756, 5.890] | 6 | +0.222 | +0.337 |

The per-language intervals overlap because they include the shared content draw; pairwise gaps are much tighter
(the script reports each pair). Seed SDs of the OpenSubtitles language means are 0.001–0.004 log2, so seeds are
not the issue; only Spanish has one seed.

| Bible reference | rho vs OS 5 MB | Bible order (easiest first) |
| --- | --- | --- |
| BPE, primary translations | 0.03 | cmn < spa < fra < rus < eng < arb |
| BPE, English → WEB | 0.60 | eng < cmn < spa < fra < rus < arb |
| BPE, English → WEB, Spanish → RV1909 | 0.66 | eng < cmn < fra < spa < rus < arb |
| Char 5-gram, primary | −0.09 | cmn < rus < spa < eng < fra < arb |
| Char 5-gram, any G3 swaps | −0.09 to 0.20 | cmn first and arb last in every case |
| Neural byte (4 shared languages, no cmn/arb) | −0.40 | spa < fra < rus < eng |
| OpenSubtitles 5 MB | | eng < fra < spa < rus < cmn < arb |

## Candidate explanations (not tested here)

- **English pivot and source language.** Most OpenSubtitles films are English originals, every other language's
  test line was selected by alignment to an English line, and subtitle translation condenses. Any of these can
  favour English in a way the Bible arm does not share. A check: score only films whose original language is not
  English (needs film metadata from OPUS), or compare against the UN arm, where all six are official originals
  or professional translations.
- **Mandarin subtitles.** OpenSubtitles Mandarin training text is as long in UTF-8 bytes as the English (1.00x;
  the Bible's Chinese Union Version is 0.81x), which suggests extra material such as Latin-script names,
  traditional/simplified mixing or formatting residue. A check on the Mac Mini, where the data lives: the share of
  non-Han characters and of traditional-only characters in `data/processed/opensubs/os-5mb/cmn/`.
- **Size and capacity.** 6x the data and 9x the parameters could change which languages benefit most. The UN
  5/50/500 MB tiers (G2) test this on fixed content.

## What this means for the paper

- Report it as an exploratory, partial cross-corpus check, not as a finding about language difficulty. The
  defensible sentence is that the only large Bible-arm gap among these six (Arabic) reappears on film subtitles,
  while the order of the other five does not carry over, and that order was within about one SESOI in the Bible
  arm and moved with the choice of English translation.
- It agrees with the Bible-arm results that content and translation dominate language (content share, translation
  fingerprint, G3): rankings of near-ties are properties of a particular corpus and translation, not of the
  languages.
- It does not touch G2 or H1–H4. Update once `os-5mb` (all 10, 3 seeds), `os-smax` and the six `un-5mb` runs are
  on main; with 10 OpenSubtitles languages the comparison has 10 shared languages (tur, pes, hun, fin are all in
  the Bible arm) and can detect rho ≈ 0.65 at p < 0.05.
