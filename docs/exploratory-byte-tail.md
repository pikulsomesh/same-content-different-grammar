# Are byte-level results settled at the final checkpoint? (exploratory, not registered)

`python scripts/byte_tail_probe.py` → `build/byte_tail_probe.md` and `.json` (about 2 s; needs only finished
`results/bible/*/{bpe,byte}/seed*/curve.jsonl` and `typology/data/features_coded.csv`; no training).

## Why

Run QC (`scripts/run_qc.py`) found byte runs still improving at the end of training while BPE runs have flattened
or overfit slightly. prereg-v1 fixes the **final checkpoint** as the primary outcome for H2 (bytes) and G1b
(BPE vs byte ranking) and has no rule to extend or extrapolate training; the code follows that (`load.py` uses the
last checkpoint and refuses unfinished runs). The registered **dev-best** secondary protects against overfitting
only: for byte runs the dev-best checkpoint is (almost always) the last one, so it repeats the final value. This
probe bounds how much the remaining improvement could matter. It changes no registered number.

## What it reports

1. Tail improvement per run (last 5 % and 10 % of steps) and the dev-best position.
2. Ranking settling: Spearman ρ of the seed-averaged ranking at each checkpoint vs the final ranking.
3. Bounded continuation: every byte run continues 1, 2 or 4 more 5 % intervals at its own last-interval rate (an
   upper bound: the cosine schedule is already at its 10 % floor). Rank shifts, largest language-mean shift, G1b,
   and an unadjusted agglutinative − fusional language-mean contrast (Esperanto excluded) under each.
4. Whether the tail tracks final bits, bytes per verse, byte premium or morphological type.
5. Seed spread per language vs the gap between neighbouring languages.

## First reading (Dec 22, 03:30 UTC; 12 byte languages, all fusional: ben deu ell eng fra hin ory pol por rus spa urd)

- Byte runs: bits per verse fell 0.29 % on average over the last 5 % (max 0.92 %); dev-best is the final
  checkpoint in 75 % of byte runs (mean position 98.6 %). BPE: dev-best at 55 % of training on average,
  0.004 log2 below final.
- Byte ranking vs final: ρ ≥ 0.979 from 50 % of training, ≥ 0.986 from 65 %. BPE ≥ 0.993 from 50 %.
- +20 % continuation: largest language-mean shift 0.034 log2 (half the 0.070 SESOI), at most 2 rank moves,
  G1b 0.776 → 0.734.
- Tail improvement tracks byte premium (ρ 0.50) and bytes per verse (0.40), not final bits (−0.08). The H2 model
  adjusts for byte premium; whether the tail differs by morphology can only be read once agglutinative byte
  languages land (Persian, Tamil, Telugu, Malayalam, Turkish are next in the queue).
- Seed spread: median 0.014 log2 under bytes vs 0.006 under BPE; median gap between neighbouring byte languages
  0.017, so neighbour swaps are within seed noise (Hindi byte spread 0.067). This, not under-training, is what
  keeps byte G1a (0.945) below BPE (0.999) on 12 tightly packed Indo-European languages.

Rerun after each collect; paper text with placeholders: the integration thread has it.
