# Exploratory: ranking uncertainty and stability (Bible arm)

**Exploratory, not pre-registered.** prereg-v1 registers seed stability (G1a) and tokenizer agreement (G1b) only.
Everything here reuses committed results on main (`e65ccfd`, Dec 22 2026); no training.

    python scripts/ranking_stability.py --json build/ranking_stability.json --figure paper/figures/fig7_ranking_stability.pdf
    python scripts/ranking_stability.py --tokenizer byte      # 12 languages, byte arm incomplete

Ranking value = the registered one: mean over the 673 held-out verses of log2 bits per verse, seed mean.
BPE: 50 study languages x 3 seeds (script controls arb-latn, uig-latn left out). 2,000 bootstrap draws, seed 0.
Runtime about 15 s.

## A. How uncertain is each rank?

Two-stage bootstrap: resample held-out verses (one draw shared by all languages, because the verses are parallel),
then seeds within each language.

| bootstrap | median 90% rank interval width | max | pairs resolved (95%) |
|---|---|---|---|
| verses + seeds | 3 ranks | 10 | 1,092 / 1,225 (89%) |
| verses only | 3 | 10 | 1,096 / 1,225 |
| seeds only | 0 | 2 | 1,211 / 1,225 |

- Uncertainty comes from **which verses** are in the test set, not from seeds. The seed-only bootstrap (what
  `scdg.analysis.metrics.rankings` reports) understates it.
- Every one of the 864 pairs that differ by more than the SESOI (0.07 log2 bits) is resolved. All 133 unresolved
  pairs differ by less than 0.035 (half the SESOI). The full range is 0.561 log2 bits; the median gap between
  neighbours is 0.0065.
- So the ranking is coarse-grained but solid: tiers are clear (Guarani, Tok Pisin, Maori 1-3; Persian, Burmese
  49-50), positions inside a tier are not. Widest intervals: Vietnamese 14-24, Malagasy 14-22, Luo 17-25.

Per-language ranks with 90% and 95% intervals: run the script (table printed), or `build/ranking_stability.json`.

## B. Does it depend on the test books?

- Ranking on one test book alone vs all eight: Spearman 0.91-0.96 (37-124 verses per book).
- Leaving one book out: Spearman >= 0.995, largest single-language shift 5 ranks (1 Thessalonians).

## C. Over training (equal content seen)

| checkpoint | 0 (untrained) | 2 | 4 | 8 | 20 | 30 | 40 (final) |
|---|---|---|---|---|---|---|---|
| Spearman with final | 0.42 | 0.959 | 0.979 | 0.990 | 0.997 | 0.999 | 1 |
| max rank shift | 47 | 10 | 7 | 6 | 5 | 1 | 0 |

- After 2 of 40 epochs (5% of training) the BPE ranking is already close to final. Curves differ mostly in level,
  not in shape: the ranking is set early, so "which language learns fastest" and "which ends lowest" are nearly
  the same question here.
- Dev-best checkpoint vs final: Spearman 0.9988, max shift 2 (dev-best epoch median 22, min 12). Overfitting
  does not reorder languages.
- **Byte models differ** (12 languages, provisional): Spearman with final 0.63 at epoch 2, 0.85 at epoch 10,
  0.98 at epoch 20. Byte models are still improving at the end (dev-best = final epoch in nearly all runs), so the
  byte ranking settles late.

## D. Equal bytes seen instead of equal content

Training corpora differ 4.4x in bytes (BPE arm), so equal epochs is not equal input. Each language's curve is
interpolated (linearly in bytes seen, from the 0-epoch point) at a byte budget that is a share of the smallest
corpus's 40-epoch total.

| budget (share of smallest total) | 5% | 10% | 20% | 50% | 100% |
|---|---|---|---|---|---|
| BPE Spearman with final | 0.77 | 0.88 | 0.94 | 0.977 | 0.997 |
| byte (12 langs) | 0.58 | 0.60 | 0.65 | 0.78 | 0.84 |

At the full budget the large-corpus languages have seen only 9 epochs, yet the BPE ranking matches the
equal-content ranking (0.997): the ordering is not an artifact of verbose translations seeing more bytes. For byte
models the choice matters more (0.84), consistent with C.

## E. Recipe multiverse (hyperparameter sweep)

`results/sweep/final-bpe/summary.csv`: 55 BPE recipes, seed 0, English, Turkish and Mandarin, dev book Mark
(training books only). Gap = log2 of the ratio of mean dev bits per verse (a different summary and split from the
test-set ranking value, so levels are not comparable to A-D).

| gap | 20 best recipes: mean (SD) | all 55: mean (SD, range) |
|---|---|---|
| eng - cmn | +0.247 (0.028) | +0.218 (0.085, +0.075..+0.537) |
| tur - eng | +0.002 (0.006) | +0.001 (0.036, -0.19..+0.05) |
| tur - cmn | +0.249 (0.030) | +0.219 (0.068) |

- Mandarin is easiest of the three under every one of the 55 recipes. English vs Turkish is a near tie whose sign
  flips in 9 of the 20 best recipes, always inside +/-0.021 (a third of the SESOI).
- Seed SD of the same gaps under the frozen recipe (test set): 0.004-0.008. Among reasonable recipes the gap moves
  about 5x more than seed noise but stays well under the SESOI; poor recipes (under-trained, no dropout) move it
  by up to 0.3 log2 bits.

## Caveats

- Bootstrap over verses treats verses as exchangeable; verses within a book share style. B (book-level) is the
  more conservative check and agrees.
- D's interpolation between checkpoints 2 epochs apart is linear in bytes; at the 5% budget some languages fall
  between epoch 0 and 2, where the curve is steep. The 5-10% numbers are rough.
- E is three languages, one seed, on the dev split.
