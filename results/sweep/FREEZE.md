# Bible-arm recipe freeze (December 21, 2026)

The pooled pilot sweep fixes the Bible-arm values marked FREEZE in the pre-registration (§3). The
frozen recipe is `configs/bible.yaml`. Every language, seed and tokenizer uses it unchanged.

## Frozen values

| Setting | Value |
| --- | --- |
| Architecture | GPT-2 decoder, 4 layers, width 128, 4 heads (head width 32), tied embeddings |
| Size | 1,448,704 parameters with BPE 4,096 (1,024 positions); 1,612,672 with bytes (6,144 positions). The non-embedding part is identical: 793,344 |
| Dropout | 0.2 |
| Optimizer | AdamW (β = 0.9, 0.95), peak learning rate 2e-3, weight decay 0.3, gradient clip 1.0 |
| Schedule | Linear warmup over 2% of steps, cosine decay to 10% of peak |
| Batch | 32 verses per step, in every language |
| Epochs | 40 (about 7,400 steps on the ~5,900-verse NT training split) |
| Context | 1,024 positions (BPE), 6,144 (bytes); no verse is ever truncated |
| Framework | PyTorch (CPU on hosted runners), as already set in `configs/bible.yaml` |

## What the pilot used

- **Languages:** English (eBible `eng-engfbv`), Turkish (`tur-turytc`), Mandarin (`cmn-cmn_cu89s`). These are the Bible arm's picks.
- **Data:** New Testament only, like the arm. Every candidate test book was excluded and never read: Romans, 1 Corinthians and Hebrews (prereg v0), and Galatians to 1 Peter (the alignment split). The pilot trained on 5,168 verses and scored only a dev book, Mark (673 verses). Merged verse ranges were dropped. The pilot data has no test split (`scripts/sweep/prepare_pilot_data.py`).
- **Metric and rule:** the rule was fixed before any run (`scripts/sweep/aggregate.py`). Each run is scored by its final dev bits per verse. The pooled score is the mean over the three languages of log₂(score / best score in that language). Lowest wins. Ties within 0.002 go to the cheaper setting.
- **Runs:** 233 pilot runs on GitHub-hosted runners. They are, in order: stage 1 (26 runs; preliminary, superseded), A (108), B (48), B-byte (18), C (9), C-seeds (12), C-byte (6) and D (6). Grids are in `scripts/sweep/stages.yaml`. Per-run curves and per-stage summaries are in `results/sweep/<stage>/`.
- **Compute cap**, fixed before stage C: at most 40 epochs, so that the 300 Bible-arm runs finish on hosted runners.

## Result

The pooled ranking over every seed-0 BPE run from stages A to D is in `results/sweep/final-bpe/summary.md`. These are the leaders:

| Point (4×128, batch 32, 40 epochs) | Pooled score | eng | tur | cmn |
| --- | --- | --- | --- | --- |
| **lr 2e-3, dropout 0.2, weight decay 0.3 (frozen)** | **0.0032** | 148.5 | 148.8 | 122.2 |
| lr 2e-3, dropout 0.3, weight decay 0.3 | 0.0052 | 148.3 | 148.1 | 123.6 |
| lr 4e-3, dropout 0.3, weight decay 0.1 | 0.0093 | 148.4 | 149.3 | 123.5 |
| lr 2e-3, dropout 0.3, weight decay 0.1 | 0.0225 | 150.1 | 150.0 | 124.9 |
| lr 2e-3, dropout 0.2, weight decay 0.1 | 0.0317 | 151.4 | 151.8 | 124.7 |

The language columns give final dev bits per verse on Mark.

**Seed noise.** Two points were rerun with seeds 1 and 2. Their pooled scores were 0.0225 / 0.0220 / 0.0201 and 0.0317 / 0.0331 / 0.0355, a seed standard deviation of about 0.002. Differences of ≥ 0.005 between points are therefore larger than seed noise. The top two points differ by 0.002, a tie by the rule. They have the same cost, so the lower score is kept.

**What mattered.**
- Epochs: dev bits kept falling from 10 to 20 (about −6%), 30 (about −1.5%) and 40 (about −1%) epochs whenever dropout was on.
- Regularization: without dropout, models overfit after epoch 8 to 13, ending 3–37% above their best.
- Size: width 128 (1.45M) beat width 192 (2.76M) at every matched setting.
- Learning rate: 2e-3 and 4e-3 were close. 1e-3 was worse.
- Other knobs: batch 16 was worse than 32. A warmup of 5% was no better than 2%. Weight decay 0.3 beat 0.1 and 0.

## Plateau check at the frozen setting (review item M2)

| Language | Dev bits at epoch 30 | 36 | 40 (final) | Best (epoch) | Final vs best |
| --- | --- | --- | --- | --- | --- |
| English | 148.71 | 147.93 | 148.46 | 147.93 (38) | +0.36% |
| Turkish | 149.57 | 148.56 | 148.84 | 148.56 (38) | +0.19% |
| Mandarin | 123.89 | 122.45 | 122.24 | 122.24 (40) | 0 |

The curves have plateaued by epochs 38 to 40. The final checkpoint is within 0.4% of the dev-best checkpoint, so reporting the final checkpoint (primary) or the dev-best checkpoint (secondary) changes little.

## Byte-level control

One recipe covers both tokenizers. The byte-level runs were checked, not tuned separately (`results/sweep/final-byte/summary.md`):
- At matched settings, bytes also prefer more epochs.
- At dropout 0.2 and 30 epochs, bytes did better with lr 4e-3 than with 2e-3 (pooled 0.000 vs 0.077).

The frozen setting itself was not run on bytes, so byte-level models may be somewhat further from their own optimum than BPE models. Language rankings within the byte control share one recipe, as the pre-registration requires. Read BPE-versus-byte level differences with this caveat.

On the pilot languages, byte runs at 40 epochs took 40–90 minutes on a 4-core runner. Languages with long verses (abugida scripts) will take longer.

## Not covered here

- **Scale arms (~10M parameters):** the pre-registration registers a separate variant-blind check for their learning rate and batch size (un-50mb/eng). `configs/scale.yaml` now pins its training values to what it inherited before this freeze (10 epochs, lr 1e-3, dropout 0.1, weight decay 0.1), so the freeze does not change it.
- **Llama robustness arm:** `configs/robustness_llama.yaml` inherits the frozen recipe and sizes its SwiGLU from width 128.
