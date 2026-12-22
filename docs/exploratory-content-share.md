# Content vs language: how much of a model's cost is what is said, and how much is the language? (exploratory)

> **Exploratory, not registered, and not a gate computation.** Provisional Bible-arm results on main at
> `e65ccfd` (Dec 22, 2026): BPE runs for all 50 languages (3 seeds each; the two Latin-script controls are
> excluded), neural byte runs for 12 languages (2–3 seeds), and the committed char and byte 5-grams. No
> training. Numbers come from `python scripts/content_share_probe.py --figure paper/figures` (a few seconds,
> CPU only, reads only `results/` and `data/bible/`). Figure: `paper/figures/fig_content_share.{pdf,png}`.

Outcome: bits per held-out verse at the final checkpoint, seed mean, 673 test verses. Seed noise is small
throughout (it accounts for 1.4% of the language x verse interaction).

## Summary

1. **Text length depends on the language; model cost barely does.** The 50 test sets differ 4.9x in UTF-8
   bytes (CV 0.48), but the BPE models' total code length differs only 1.48x (CV 0.10). The log-log
   elasticity of total bits on total bytes is **0.12** (90% bootstrap CI over languages 0.08 to 0.16). A model
   whose cost followed text length would have slope 1. On the 12 languages with neural byte runs, the BPE
   elasticity is 0.004 and the byte model's 0.09.
2. **Per-verse cost is mostly the verse.** In a two-way decomposition of log2 bits per verse (language x
   verse, complete and balanced), the verse accounts for **86.0%** of the variance (90% verse-bootstrap CI
   84.7–87.1), the language for **2.8%** (2.6–3.1) and the language x verse interaction for **11.2%**
   (10.3–12.2). The same split of log2 *bytes* is 55% verse, **39% language**, 7% interaction: the language
   share of length is mostly compressed away by the model. In absolute terms, language means of log2 bits have
   SD 0.13 (range 0.56), verse means SD 0.74, interaction SD 0.27.
3. **Verse difficulty agrees across languages, also beyond length.** Language-centred per-verse log2 bits
   correlate across language pairs at median r = 0.89 (min 0.76). Most of the verse term is the amount of
   content: log2 English word count explains 78% of it (slope 0.89), the cross-language mean verse length 89%.
   That leaves about 18.5% of the total variance as verse difficulty beyond word count, and after a
   per-language regression on English word count the residual difficulty still correlates at median r = 0.63
   (min 0.35, max 0.85). The same verses are hard for reasons other than length, in every language.
4. **The interaction is mostly the translation.** Within each language, how much longer this translation made
   this verse than usual (the byte interaction) explains 38% of the bits interaction; proper-noun and
   divine-name density add 1%. No single direction dominates (first SVD component 11% of the interaction,
   then 5% and 4%). Per-language interaction size does not track script (RMS 0.26 for both <1.3 and ≥1.3
   UTF-8 bytes per character) but does track translation style (meaning-based 0.28, n = 30; formal 0.23,
   n = 18; literal 0.22, n = 2). Largest: heb, jav, ind, pes, ipk; smallest: zul, epo, tur, swh, ell. The
   companion fingerprint analysis (paper-improvements item 5) shows this residual belongs to the translation,
   not the language.
5. **It is a property of good models of the text, not of neural nets.** The char 5-gram gives almost the same
   split (85.3 / 5.3 / 9.4%, elasticity 0.125); the neural byte model on 12 languages 91.2 / 1.3 / 7.5% (BPE on
   the same 12: 90.5 / 0.5 / 9.0%). Only the byte 5-gram, which pays a per-byte script tax, keeps a large
   language share (22.1%, elasticity 0.64).

| model | languages | verse | language | interaction | elasticity | bits max/min | median pair r |
|---|---:|---:|---:|---:|---:|---:|---:|
| neural BPE | 50 | 86.0% | 2.8% | 11.2% | 0.120 | 1.48 | 0.89 |
| neural byte | 12 | 91.2% | 1.3% | 7.5% | 0.090 | 1.24 | 0.92 |
| neural BPE, same 12 | 12 | 90.5% | 0.5% | 9.0% | 0.004 | 1.15 | 0.90 |
| char 5-gram | 50 | 85.3% | 5.3% | 9.4% | 0.125 | 1.81 | 0.91 |
| byte 5-gram | 50 | 69.9% | 22.1% | 8.0% | 0.644 | 2.74 | 0.90 |
| *log2 bytes (text length)* | 50 | 54.7% | 38.7% | 6.6% | – | 4.87 (bytes) | – |

## What this means for the paper

* A clean descriptive headline that needs no hypothesis test: on content-parallel text, **what is said
  determines a small LM's cost far more than the language it is said in**. Language differences are real and
  reliable (seed noise is tiny and the ranking is stable), but they are small next to content, about 3% of
  per-verse variance against 86%.
* It is the written-text, small-LM analogue of Coupé et al. (2019), who found information rates of about
  39 bits/s across 17 spoken languages despite very different syllable rates: here, bytes per verse vary
  4.9x and bits per verse 1.48x. It sharpens Mielke et al. (2019), whose mixed model on Bible text separates
  per-verse and per-language difficulty, by giving the variance shares, and it explains why normalizing by
  characters or bytes (Cotterell et al., 2018 normalize by English characters) matters so much: length is
  largely a property of the language and its script, cost is not.
* It bounds the grammar question. Whatever grammar does, it acts inside a 3% language share (plus whatever
  part of the 11% interaction is linguistic rather than translational).

## Caveats

* Exploratory, provisional runs, and descriptive. Shares depend on the outcome scale (log2 bits per verse)
  and on the verse sample (673 test verses from the held-out NT books).
* Verse content is not perfectly parallel: translators add and drop material (see
  docs/exploratory-rankings.md on Persian and Indonesian), which inflates the interaction and the
  language term, so the content share is if anything a lower bound.
* Bits from a 1–10M-parameter model are an upper bound on the information in the text, not an estimate of it.
* The byte-run comparison covers 12 mostly Indo-European languages.
* Script is coded by a crude proxy (UTF-8 bytes per character from `data/bible/covariates.csv`).
