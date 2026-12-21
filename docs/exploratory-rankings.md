# Why do Odia, Indonesian and Persian rank where they do? (exploratory)

> **Exploratory, not registered.** This note looks at provisional Bible-arm results (29 of 50 languages
> with BPE runs on main at `f1320a5`, Dec 21 2026; Indonesian has 2 seeds, Javanese 1) and the
> committed n-gram baselines. None of it changes the registered analysis. Numbers come from
> `python scripts/ranking_probe.py` after `python data/bible/prepare_bible.py all`.

Outcome throughout: mean log2 bits per held-out verse (test books), lower = easier. Seed SDs of the
BPE language means are 0.001–0.010, so the gaps below are not seed noise. SESOI is 0.07.

## Summary

| Language | BPE rank (of 29) | byte 5-gram | char 5-gram | Main explanation |
|---|---|---|---|---|
| Odia (ory) | 2 | 25 | 5 | Byte 5-gram gap is the known multi-byte-script artifact. Easiness is mostly the translation: a formal IRV text, compared with Biblica contemporary paraphrases for Hindi and Bengali. |
| Indonesian (ind) | 26 | 18 | 29 | The chosen translation (Terjemahan Sederhana Indonesia) is expansive: 1.68× English characters on the test books. The G3 second translation is 0.35 log2 cheaper under the char 5-gram. |
| Persian (pes) | 28 | 20 | 27 | The chosen translation (Open Persian Contemporary Bible) adds explanatory clauses, more so in the epistles (test books) than in training. Hard under every model, so not a tokenizer or byte artifact. No second Persian translation was available to confirm. |

The common thread is **translation choice**, not language: mean BPE rank is 11.2 for the 12 formal
translations and 18.4 for the 16 meaning-based ones, and where G3 gives a second translation the
char 5-gram moves by up to 0.35 log2 (below), which is about 45% of the whole cross-language range
(char 5-gram 7.52–8.29).

## Odia: easy under BPE and char, hard under byte 5-gram

- **The byte 5-gram disagreement is a script artifact, not an Odia fact.** Odia uses 3 UTF-8 bytes
  per character, so a 5-byte context is under 2 characters. Every Brahmic and Thai/Myanmar script
  drops the same way (Hindi 14→22, Telugu 18→23, Bengali 19→24, Thai 23→27). Under the char 5-gram,
  which has equal context in characters, Odia is rank 5. This is why the char 5-gram is the
  registered refit baseline and the byte 5-gram is labelled not script-neutral (prereg §5, PR 30).
- **No data bug found.** 2 of 673 Odia test verses appear verbatim in training (Hindi IRV 2,
  Bengali 2, Indonesian 3), char 20-gram overlap with training is 0.085 (Vietnamese 0.079,
  Tamil 0.090), and Odia is cheaper than Hindi on 62% of verses (median −0.10 log2), so the
  advantage is broad, not a few verses.
- **Translation style explains most of it.** `ory` is the Indian Revised Version (formal); `hin` and
  `ben` are Biblica contemporary translations (meaning-based). The Hindi IRV (`hin__hin2017`, same
  revision project as the Odia) is 0.064 log2 cheaper than `hincv` under the char 5-gram, and Odia
  vs Hindi IRV is then only −0.05, below the SESOI.
- Low bits per character for Odia (1.53 BPE, 1.64 char 5-gram) is orthographic: conjuncts spell one
  akshara with several code points (consonant + virama + consonant), which adds cheap characters.
  Compare total bits per verse, not bits per character.

## Indonesian: unexpectedly hard

- `ind` is *Terjemahan Sederhana Indonesia*, a simplified, explicating translation. It is 1.52×
  English characters on the training books and 1.68× on the test books (Javanese, also a
  meaning-based NT, is 1.36× and 1.62×). Per character it is the cheapest language in the sample
  (1.14 bits/char), so the cost is length, that is, added words, not an unpredictable script or morphology.
- The G3 second translation `ind__indags` (*Alkitab Gratis untuk Semua*, 1.24× English) is
  **0.354 log2 cheaper** under the char 5-gram (8.357 → 8.003), which would move Indonesian from
  rank 29 to about 23 of 29. Caveat: `indags` is itself translated from the English FBV (the `eng`
  pick), so it may sit unusually close to English content.
- Indonesian vs Javanese per verse: +0.10 mean, but +0.03 at equal length. The gap is length.

## Persian: unexpectedly hard

- Hard under BPE (28), char 5-gram (27) and the byte 5-gram (20, where Arabic script's 2 bytes per
  character still pushes it below Latin scripts). A tokenizer artifact cannot explain the char model.
- `pesopcb` paraphrases heavily and adds content. Examples from the test books:
  - GAL 4:28. English: "we are children of promise just like Isaac". Persian: "Dear brothers, you and I,
    like Isaac, are children who were born according to God's promise."
  - EPH 5:17. English: "find out what the Lord's will is". Persian adds "do not act without
    thinking ... and live according to it".
- The expansion is larger in the test books: Persian is 0.99× English characters in training but
  1.09× in the test books (Urdu 1.02× and 1.04×). A model trained on the gospels and Acts then meets
  epistles with extra explanatory material.
- Against Urdu (same script family, similar lexicon) Persian costs +0.31 log2 per verse (median
  +0.30, more on 79% of verses), and +0.27 at equal length. Its vocabulary is also richer (8,638 vs
  5,698 word types; hapax ratio 0.38 vs 0.29, from `data/bible/covariates.csv`).
- Minor orthographic noise, unlikely to matter much: the ezafe on final h is written two ways
  (U+06C0 ۀ 595 times, h + U+0654 hamza 958 times), and quotes mix «» and “”.
- Tokenizer detail worth knowing: `PRETOKENIZE_PATTERN` (`src/scdg/tokenizers.py`) puts ZWNJ
  (U+200C, \p{Cf}) in its own pre-token, so BPE cannot merge across it. Persian has 1.7 ZWNJ per test
  verse (mostly the verbal prefix می‌), so a word like می‌کنم is always ≥3 tokens. The ZWNJ token itself
  should be nearly free to predict, and the char 5-gram ranks Persian hard without it, so this is
  not the explanation. The recipe is frozen; changing it would be a deviation.
- Not confirmed: no open second Persian translation fills all units (`pesOPV` misses some), so G3
  cannot separate the translation from the language here.

## Across the 29 languages

- BPE rank vs test-book length relative to English: Spearman 0.63. Vs the SD of per-verse log length
  ratio to English (a paraphrase marker): 0.49. Vs test/train expansion shift: 0.37.
- A linear fit of BPE log2 bits on log2 test length (24 space-segmented alphabetic languages) leaves
  Persian (+0.25) and Uyghur (+0.13) as the largest positive residuals and Odia (−0.13) as the
  largest negative one.
- G3 second translations under the char 5-gram (main → second): hin −0.064, ind −0.354, tam −0.230,
  eng −0.129, spa +0.033, vie −0.042, swh −0.011, cmn +0.165. Switching to a formal text lowers bits
  (hin, tam, eng, vie); switching to an easy-to-read text raises them (cmn).

## What this suggests (for discussion, not adopted)

1. Expect G3 (translation noise vs language differences) to be close: the char 5-gram already shows
   swaps of 0.1–0.35 log2 for 4 of 8 languages. The neural `bible-xt` runs will say for sure.
2. Report translation style and test-book length premium next to every ranking, and flag Indonesian,
   Persian, Tamil, Javanese and Myanmar as paraphrase-heavy picks.
3. If a Persian second translation that fills all units turns up, add it as a G3 reserve.
