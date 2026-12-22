# Why do the BPE models lose to the char 5-gram on Chinese, Japanese and Korean? (exploratory)

> **Exploratory, not registered.** This note uses the committed Bible-arm results on main at `3a153fd`
> (Dec 22 2026; 52 language directories, 3 BPE seeds each) and the committed char 5-gram scores. It changes
> nothing in the registered analysis or configs. Numbers come from `python scripts/cjk_gap_probe.py` after
> `python data/bible/prepare_bible.py all` (about 2 minutes on 4 cores, no training). The probe fits two extra
> Kneser-Ney models in memory on the training books only (a char 8-gram, and a 4-gram over each language's
> own BPE tokens) and writes nothing under `results/`.

Outcome throughout: mean log2 bits per held-out verse (test books), lower is better. The **gap** is the
BPE model minus the char 5-gram, so a positive gap means the neural model loses. SESOI is 0.07.

## Short answer

1. **The gap is small.** Japanese +0.058, Korean +0.048, Chinese +0.042, and Amharic +0.035 is the fourth
   language with a positive gap. All are below the SESOI, and the BPE model still wins on 30–37% of verses.
   Every other language has a negative gap (Hebrew −0.013 is next; English −0.180; median −0.163).
2. **It is mostly about the baseline, not the network.** In large-inventory scripts one character carries a
   syllable or a morpheme, so a 5-character window already spans several words and the char 5-gram is close to
   its ceiling (going to 8 characters gains under 0.01 for cmn, jpn and kor, against 0.07–0.27 everywhere
   else). In alphabetic scripts the same 5-character window is about one word, so the char 5-gram is weak and
   the neural model beats it easily. The CJK "loss" is that the baseline is unusually strong there.
3. **Byte-level BPE with 4,096 tokens is a poor unit for these scripts.** Even an n-gram does worse on the BPE
   tokens than on characters: a token 4-gram is 0.03–0.12 log2 worse than the char 5-gram in cmn, jpn, kor and
   amh, but *better* (by up to 0.35) in 45 of the other 48 language directories; the 3 exceptions
   (Hebrew, Thai, Telugu) are within 0.015. The vocabulary spends 1,329 (cmn), 770 (jpn) and 564
   (kor) of its 4,096 slots on single characters and another 470–810 on byte fragments of characters, which
   leaves few multi-character merges. 57% of Chinese test tokens are single characters, and 14% of Japanese
   test tokens are byte fragments of a character.
4. **Measured against an n-gram on its own tokens, the network does as well in jpn and kor as elsewhere.** It
   beats the token 4-gram by 0.063 (jpn) and 0.062 (kor), close to the cross-language median of 0.052.
   **Chinese is the exception:** the network only ties its token 4-gram (+0.009, the only language where it does
   not win), and it overfits most (below).

## Decomposition

gap = (neural BPE model − token 4-gram) + (token 4-gram − char 5-gram). The first term is what the network adds
over an n-gram on the same units; the second is how good the BPE unit is compared with characters.

| Language | gap | neural − token 4-gram | token 4-gram − char 5-gram | char 5-gram − char 8-gram | dev-selected ES gain | chars/token | char types (train) |
|---|---|---|---|---|---|---|---|
| jpn | +0.058 | −0.063 | +0.121 | +0.009 | 0.005 | 2.00 | 1,522 |
| kor | +0.048 | −0.062 | +0.110 | +0.007 | 0.012 | 2.50 | 966 |
| cmn | +0.042 | +0.009 | +0.033 | +0.004 | 0.020 | 1.45 | 2,162 |
| amh | +0.035 | −0.030 | +0.065 | +0.024 | 0.012 | 2.67 | 242 |
| heb | −0.013 | −0.017 | +0.004 | +0.088 | 0.011 | 3.14 | 64 |
| tha | −0.049 | −0.065 | +0.015 | +0.080 | 0.001 | 4.34 | 73 |
| tur | −0.082 | −0.028 | −0.053 | +0.122 | 0.005 | 3.90 | 83 |
| hin | −0.128 | −0.047 | −0.081 | +0.090 | 0.005 | 3.95 | 83 |
| eng | −0.180 | −0.021 | −0.159 | +0.125 | 0.009 | 3.99 | 77 |

Across all 52 language directories (the 50 plus `uig-latn`, `arb-latn`):

- the unit term (token 4-gram − char 5-gram) tracks the gap closely (Spearman +0.95) and has SD 0.100, against a
  gap SD of 0.118;
- the network term (neural − token 4-gram) correlates only +0.47 with the gap and has SD 0.037;
- how far the char 5-gram is from saturation (char 5-gram − char 8-gram) correlates −0.88 with the gap.

So most of the cross-language spread in the gap, and the sign flip for CJK, comes from how well characters
versus BPE tokens suit an n-gram in each script, not from the network.

## Why the BPE unit is weak here

- **Vocabulary budget.** Byte-level BPE starts from 256 bytes, and each CJK character is 3 UTF-8 bytes, so a
  character needs two merges before it is one token. With 1,000–2,000 distinct characters in about 0.2–0.4 M
  training characters, most of the 4,096 merges go to making whole characters (and the byte pairs on the way),
  not to words. Chinese ends up at 1.45 characters per token, almost a character model, with 57% of test tokens
  being single characters.
- **Byte fragments.** Characters that are too rare to earn their own merge are spelled as 2–3 byte pieces. In
  Japanese that is 14% of test tokens (kanji in particular); the network then has to predict a character in
  several steps from sparse statistics.
- **Rare characters carry the gap.** Verses that contain a character seen fewer than 5 times in training have
  about twice the mean gap: cmn +0.091 on 200 verses (vs +0.042 overall), jpn +0.125 on 141, kor +0.093 on 57,
  amh +0.117 on 19. In Chinese these verses account for roughly 64% of the total gap. Kneser-Ney backs off to
  the character's unigram count with a well-calibrated discount; the network has to learn an embedding for a
  token it has seen a handful of times.
- No missing whitespace explanation is needed: Korean is space-separated and still shows the effect, and Amharic
  (an alphabetic-syllabary of 242 signs, space-separated) shows a smaller version of it. The common factor is a
  large character inventory with few characters per word.

## Chinese: a small neural-specific part

- Chinese has the fewest training tokens of any language (146 k; median about 200 k), but every run gets the same
  7,360 steps, so it makes the most passes over its data. Its seed-0 test curve bottoms out at 45% of training
  (225.3 bits/verse) and ends 2.4% higher (231.3), the largest rise of any language (median about 1%).
- Choosing the checkpoint by dev bits would recover 0.020 of its 0.042 gap (median gain across languages 0.005).
  Korean (144 k tokens) and Amharic (163 k) recover 0.012 each, Japanese only 0.005.
- This is the same recipe for every language by design (prereg; frozen recipe, PR 106), and per-language early
  stopping would be a deviation. It is reported here only to size the effect: even with the best dev checkpoint,
  all three CJK gaps stay positive (cmn +0.020, kor +0.035, jpn +0.053).

## What this means for the paper (suggestion only; `paper/` is owned by another thread)

- Do not read "the char 5-gram beats the neural model on cmn/jpn/kor" as the network failing on these languages.
  The char 5-gram is a much stronger baseline in large-inventory scripts than in alphabetic ones; it is not
  script-neutral in strength even though it is script-neutral in context length.
- The neural model's margin over an n-gram on the *same units* is a fairer cross-language comparison; on that
  measure jpn and kor are typical and only cmn is weak.
- The tokenizer cost in CJK is a known property of a small byte-level BPE vocabulary. It is part of the frozen
  recipe and applies to the registered BPE outcome; the registered byte-level runs, where present, are the check
  that the CJK rankings are not a tokenizer artifact (compare with the tokenizer-agreement figure).

## Caveats

- The token 4-gram uses the same tokenizer recipe as `scdg.train` and reproduces the test token counts in
  `meta.json` (for example cmn 18,745 + 673 EOS = 19,418), but token ids are fed to `scdg.ngram` as private-use
  characters, so a token unseen in training is charged the char model's escape cost. This is rare.
- "Byte fragment" means a token that does not decode to whole characters. In 2-byte scripts such as Hebrew many
  merges cross character boundaries, so that share (50% for Hebrew) is not comparable with CJK.
- Rare-character and early-stopping splits are descriptive and were chosen after seeing the data.
