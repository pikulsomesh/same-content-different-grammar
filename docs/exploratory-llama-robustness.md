# Exploratory: the ranking under a Llama-style architecture

**Status: exploratory** (prereg-v1 §2 and §5 list Llama-style robustness as exploratory; no test is
registered for it). Run `python scripts/llama_robustness.py` to reproduce every number here.

The Llama-style runs (`configs/robustness_llama.yaml`: RMSNorm, SwiGLU, RoPE) use the GPT-2 Bible
runs' data, BPE tokenizer, depth, width and training recipe. The recipe was tuned on GPT-2 only.
The measure is mean log2 bits per held-out verse (673 verses). Llama has one seed; GPT-2 is the mean
of three. Llama has 131,200 fewer parameters (1,317,504 against 1,448,704) because RoPE replaces the
learned position table; the parameter count outside the embeddings matches.

10 of the 12 planned languages have results on main. Swahili and Tagalog were still training on
December 22, 2026.

| Language | GPT-2 | GPT-2 seed SD | Llama-style | Difference |
| --- | ---: | ---: | ---: | ---: |
| cmn | 7.647 | 0.001 | 7.617 | -0.030 |
| tur | 7.669 | 0.005 | 7.631 | -0.038 |
| rus | 7.710 | 0.004 | 7.674 | -0.036 |
| eng | 7.723 | 0.003 | 7.683 | -0.040 |
| hin | 7.753 | 0.005 | 7.713 | -0.040 |
| jpn | 7.777 | 0.004 | 7.738 | -0.039 |
| fin | 7.815 | 0.002 | 7.787 | -0.028 |
| tha | 7.844 | 0.012 | 7.806 | -0.039 |
| tam | 7.892 | 0.003 | 7.849 | -0.042 |
| arb | 7.945 | 0.003 | 7.893 | -0.052 |

- The ranking is identical: Spearman 1.00, none of the 45 language pairs swaps (also against GPT-2
  seed 0 alone).
- Llama-style needs fewer bits in all 10 languages: 0.028 to 0.052 log2 bits per verse (total bits
  2 to 4% lower).
- The shift is close to uniform. The gap between any two languages changes by at most 0.024, about a
  third of the smallest effect of interest (0.07). The 10 languages span 0.30, and 29 of the 45 pairs
  differ by more than 0.07 under GPT-2.

**Limits.** One Llama seed, BPE only, one model size, and 10 languages chosen in advance for variety.
Both models are small decoder-only transformers, so this does not speak to other model families,
byte input or larger scales.
