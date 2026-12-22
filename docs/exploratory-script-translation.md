# Tokenizer, script and translation effects in the Bible arm (exploratory)

> **Exploratory, not registered, and not a gate computation.** Provisional Bible-arm results on main at
> `b50140c` (Dec 22, 2026): BPE runs for all 50 languages plus the two Latin-script controls (3 seeds each),
> neural byte runs for 10 languages (3 seeds), the committed byte and char 5-grams for every language and G3
> second translation, and 2 neural G3 runs (`eng__engwebp` seed 1, `spa__spaRV1909` seed 0). No training was
> run for this note. Numbers come from `python scripts/script_translation_probe.py` after
> `python data/bible/prepare_bible.py all` (about 1 minute in total, CPU only).

Outcome: mean over the 673 held-out verses of log2 bits per verse, lower = easier. Seed SDs of language means
are 0.001–0.010 for BPE and 0.002–0.028 for byte (Hindi byte is the noisiest). SESOI is 0.07 log2.

## Summary

1. **Byte vs BPE disagree mainly through a script tax on the byte model.** The byte model's excess over the char
   5-gram tracks UTF-8 bytes per character almost perfectly (r = 0.94 over 10 languages; about +0.12 log2 per
   doubling of bytes/char). The BPE model's gain over the char 5-gram is a separate, language-specific term that
   does not follow script (r = 0.43). Hindi and Urdu fall in the byte ranking for different reasons: Hindi pays the
   largest script tax (2.57 bytes/char), Urdu has one of the largest BPE gains.
2. **Polish is not a disagreement.** It is last of the 10 under both neural models and 39–40 of 50 under BPE and
   the char 5-gram. It only moves up under the byte 5-gram (rank 26), because Latin script is cheap in bytes.
3. **Script alone costs BPE about 0.02 log2.** Rendering the same Arabic text in a lossless 1:1 Latin
   romanization changes BPE by +0.021 (char 5-gram: exactly 0, as it should for a 1:1 map), Uyghur Latin vs
   Arabic by +0.022. Both are below the SESOI and about 4% of the BPE cross-language range. The byte 5-gram
   moves by −0.27 and −0.52 on the same pairs.
4. **Translation choice is large.** Swapping in the G3 second translation moves the char 5-gram by 0.01–0.35
   log2 (4 of 8 at or above the SESOI); the two neural BPE swaps match the char 5-gram within 0.01
   (English −0.122 vs −0.129, Spanish +0.036 vs +0.033). On a BPE-scale proxy, translation variance is
   comparable to or larger than language variance, so **the registered G3 may well fail** (see the caveats).

## A. Neural byte vs BPE (10 languages with both)

| lang | BPE (rank of 10) | byte (rank) | byte − BPE | byte − char5 | BPE − char5 | bytes/char |
|---|---|---|---|---|---|---|
| por | 7.733 (7) | 7.809 (3) | +0.075 | −0.071 | −0.146 | 1.03 |
| spa | 7.649 (1) | 7.726 (1) | +0.077 | −0.088 | −0.165 | 1.02 |
| deu | 7.781 (9) | 7.883 (7) | +0.101 | −0.076 | −0.178 | 1.01 |
| rus | 7.710 (4) | 7.831 (4) | +0.121 | +0.036 | −0.084 | 1.81 |
| fra | 7.680 (2) | 7.808 (2) | +0.128 | −0.106 | −0.234 | 1.05 |
| eng | 7.723 (5) | 7.854 (5) | +0.131 | −0.049 | −0.180 | 1.01 |
| pol | 7.838 (10) | 7.985 (10) | +0.147 | −0.051 | −0.198 | 1.07 |
| ell | 7.703 (3) | 7.866 (6) | +0.163 | −0.019 | −0.182 | 1.82 |
| hin | 7.753 (8) | 7.979 (9) | +0.226 | +0.097 | −0.128 | 2.57 |
| urd | 7.731 (6) | 7.972 (8) | +0.241 | +0.034 | −0.207 | 1.78 |

- Spearman between the two neural rankings is 0.79. The byte model is worse everywhere (+0.08 to +0.24).
- The gap splits into two terms, using the char 5-gram (equal context in characters for every script) as a common
  reference: byte − BPE = (byte − char5) − (BPE − char5).
  - **byte − char5** is a script term: −0.05 to −0.11 for Latin, −0.02 to +0.04 for Greek, Cyrillic and
    Perso-Arabic (about 1.8 bytes/char), +0.10 for Devanagari (2.57). r with log2 bytes/char = 0.94.
  - **BPE − char5** is a language/text term: from −0.08 (Russian) to −0.23 (French). It does not follow script
    (r = 0.43) or word-form richness (r = 0.23 with word MATTR). Russian (Synodal, 1876) gets the smallest BPE
    gain, which is why it holds rank 4 under both models despite its 1.81 bytes/char.
- **Hindi** (rank 8 → 9): largest script term (+0.097). **Urdu** (6 → 8): a modest script term (+0.034) but a
  large BPE gain (−0.207; Urdu has the fewest word types of the 10, 5,698), so BPE flatters it most.
  **Greek** (3 → 6) is the same pattern as Urdu. **Portuguese and German** move up under byte because their
  BPE gain is small relative to their near-zero script cost.
- **Not a training-length artifact in the ranking.** Byte models are still improving at the end (mean log2 bits
  drop 0.019–0.030 over the last 20% of training, best checkpoint = final), while BPE models are past their best
  (final 0.005–0.014 above the minimum). Both are nearly uniform across languages, so they shift the byte level,
  not the order. A longer byte schedule would shrink the gap by a few hundredths, not close it.
- **The tax is a language-level cost, not a per-character one.** Within each language, a verse's byte − BPE gap
  is unrelated to its share of multi-byte UTF-8 (|r| ≤ 0.15). Reading: the small byte model spends capacity
  learning to spell a multi-byte script, and that cost is spread over the whole text. (The test is weak in
  non-Latin languages, where almost all letters are multi-byte.)

## B. All 50 languages: BPE vs byte 5-gram vs char 5-gram

- Spearman: BPE–char5 0.72, BPE–byte5 0.68, byte5–char5 0.50. The byte 5-gram's excess over the char 5-gram
  tracks log2 bytes/char with r = 0.89, the same script tax as the neural byte model, only larger.
- Ranks of 50 (BPE, byte5, char5): Hindi 30, 43, 21; Urdu 27, 39, 31; Polish 39, 26, 40.
- Largest BPE vs byte5 moves: Odia 10 → 46, Assyrian Neo-Aramaic 5 → 34, Yoruba 7 → 24, Greek 22 → 35 (all
  multi-byte or diacritic-heavy) and, upwards, Finnish 38 → 20, Iñupiaq 48 → 31, Portuguese 28 → 11, Hungarian
  34 → 18, German 33 → 19 (all near 1 byte/char). Tok Pisin 2 → 22 is the one large move not tied to bytes; it
  is also 37 under the char 5-gram, so its BPE ease is BPE-specific (its BPE vocabulary saturates at 3,419 types).
- So the registered caution holds: the byte 5-gram is not script-neutral and should not be read as a language
  ranking; byte-level neural results carry a smaller version of the same tax.

## C. Script controls (same text, different script)

| pair | model | native | Latin | Latin − native | verses Latin costlier |
|---|---|---|---|---|---|
| uig vs uig-latn | BPE (3 + 3 seeds) | 7.950 | 7.972 | +0.022 | 60% |
| uig vs uig-latn | char 5-gram | 8.075 | 8.119 | +0.044 | 86% |
| uig vs uig-latn | byte 5-gram | 8.660 | 8.140 | −0.520 | 0% |
| arb vs arb-latn | BPE (3 + 3 seeds) | 7.945 | 7.966 | +0.021 | 62% |
| arb vs arb-latn | char 5-gram | 8.168 | 8.168 | 0.000 | — |
| arb vs arb-latn | byte 5-gram | 8.649 | 8.379 | −0.270 | 0% |

- **arb-latn is a clean check.** The romanization maps each character to one character, so a char 5-gram must
  score both identically, and it does to the last digit. Under BPE, Latin costs +0.021 (seed SDs 0.002, so it is
  real but small); tokens per verse barely change (42.7 vs 41.3). The likely source is how 4,096 byte-level merges
  fall on 2-byte Arabic letters and harakat vs 1–3-byte Latin letters and modifier letters; we did not chase it.
- **uig-latn is a separate edition** of the same translation, not a character map: 1.5% more characters, case
  (Arabic script has none), em dashes, 78 vs 54 character types. The char 5-gram difference (+0.044) is therefore
  an upper bound on the script effect; capitals do not explain it (per-verse r = −0.14; verses with no capitals
  still show +0.079). Under BPE it is +0.022, the same as the clean Arabic pair.
- **Takeaway:** at fixed content, changing script moves BPE results by about 0.02 log2, below the SESOI and about
  4% of the 50-language BPE range (0.56). The large writing-system effects in the byte 5-gram (−0.27, −0.52) are
  UTF-8 length. This supports reading BPE rankings as mostly script-neutral, with bytes per character a
  covariate rather than a driver. Only two pairs, both with Latin as the target, so it does not cover
  abugidas or logographic scripts (the `hin-cf-romanize` counterfactual will).

## D. Translation choice (G3 second translations)

| second translation (style) | char5 Δ | byte5 Δ | BPE Δ (runs) | char5 rank of 50, main → swapped |
|---|---|---|---|---|
| eng__engwebp (formal) | −0.129 | −0.128 | −0.122 (1) | 25 → 10 |
| spa__spaRV1909 (formal) | +0.033 | +0.036 | +0.036 (1) | 13 → 15 |
| hin__hin2017 (formal) | −0.064 | −0.093 | — | 21 → 15 |
| tam__tam2017 (formal) | −0.230 | −0.209 | — | 43 → 25 |
| vie__vie1934 (formal) | −0.042 | −0.058 | — | 29 → 23 |
| swh__swhulb (literal) | −0.011 | −0.011 | — | 30 → 29 |
| cmn__cmnfeb (easy-to-read) | +0.165 | +0.158 | — | 2 → 9 |
| ind__indags (meaning-based) | −0.354 | −0.353 | — | 50 → 39 |

- 4 of 8 swaps are at or above the SESOI; the largest (Indonesian, 0.35) is 63% of the whole 50-language BPE
  range. Moving from a meaning-based to a formal text lowers bits in 5 of 6 cases; moving to an easy-to-read text
  raises them (Mandarin).
- The two neural BPE swaps agree with the char 5-gram within 0.01, so the char 5-gram deltas look like a usable
  stand-in for the BPE deltas until the 24 `bible-xt` runs land.
- **Variance-share proxies (not G3).** Using the registered method-of-moments form (translation variance = mean
  Δ²/2; language variance net of the translation variance carried by single-translation means):
  - char 5-gram only: translation 0.0143 vs language 0.0161, share **0.47**;
  - BPE scale (neural Δ where run, char5 Δ otherwise, BPE language means): share **0.79**, 95% bootstrap
    0.15–1.00. BPE compresses the cross-language spread (SD 0.13) more than it compresses translation swaps.
  The registered G3 fails when the share is ≥ 0.20. Both proxies are well above that.
- **Caveats.** 6 of the 8 BPE deltas are char 5-gram stand-ins; the CI is very wide with 8 pairs; seed noise is
  ignored (it is tiny next to these deltas); `ind__indags` and `eng` share a source (the English FBV), and the
  Indonesian swap alone carries much of the translation variance. Without Indonesian the BPE-scale proxy is
  still 0.41 (translation variance halves to 0.0073). The registered G3 uses only the neural `bible-xt` runs.

## What this suggests (for discussion, not adopted)

1. Plan for G3 failing. Under the registered outcomes that means the full 50-language synthetic corpus; the
   synthetic-arm plan (DEVIATIONS 2026-12-21) already covers that case.
2. In the paper, present byte-vs-BPE differences as script tax plus language-specific BPE gain, with the
   arb/arb-latn result as the direct evidence that script itself is nearly free for BPE.
3. Report translation style and the G3 swap sizes next to every ranking; single-translation language rankings
   carry a translation component about as large as the language differences.
