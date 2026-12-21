# Decision gate G1–G3: pre-written results

Registered in prereg §6. The gate decides whether a synthetic, content-identical corpus is generated.
Its script (`src/scdg/analysis/gates.py`) is committed before any gate input exists and its output
is accepted as is. A ranking orders languages by mean held-out log₂ bits per verse (or per UN
document).

Reachability: G1a and G2 are dominated by orthographic length (byte premium and script), so in
simulation they pass with ρ of about 0.99 and 1.00 whatever grammar does (prereg §6, review M3). A
pass is therefore weak evidence about grammar and is always reported beside the
writing-residualized value. G3 has no simulation; its outcome is genuinely open.

Where the paper reports the gate: one short paragraph in Results and the details in Appendix D. The
synthetic arm is a pre-registered contingency; unless the gate triggers it, it gets one paragraph,
not a section (review M3).

---

## G1a: seed stability (gate)

Minimum Spearman's rank correlation (ρ) over the 6 seed pairs (3 pairs × 2 tokenizers); pass if
≥ 0.90.

### Pass

**Results paragraph.** Rankings of the 50 languages were stable across random seeds: the smallest
Spearman correlation between any two seeds' rankings was ρ = ⟨min⟩ (⟨pair⟩), against a registered
threshold of 0.90; the six pairwise values ranged from ⟨lo⟩ to ⟨hi⟩. Because between-language
differences in bits per verse are dominated by how many bytes each writing system needs, this check
guards against training noise, not against confounds. On rankings of the residuals after removing
the writing-system block (log byte premium, script type and space separation), the minimum was
ρ = ⟨min_resid⟩ (reported, not a gate).

**Abstract sentence.** Not used in the abstract.

**Headline claim.** "Language rankings are reproducible across seeds (minimum ρ = ⟨min⟩)." Does
not license: "rankings reflect grammar".

### Fail

**Results paragraph.** Rankings were not stable across seeds: the smallest pairwise Spearman
correlation was ρ = ⟨min⟩ (⟨pair⟩, tokenizer ⟨tok⟩), below the registered 0.90. Under the
registered rule this means the Bible arm is too noisy to rank languages, and the full 50-language
synthetic corpus is generated. ⟨Describe which languages move between seeds, and the failed-run
log for them.⟩ The H1–H3 results below are reported as registered but with this caveat; their
intervals already include seed variance through the language-by-seed random effect.

**Abstract sentence.** "Language rankings on the Bible were not stable across random seeds (minimum
ρ = ⟨min⟩), so a pre-registered synthetic corpus was generated."

**Headline claim.** "At ~2M parameters and 1 MB per language, seed noise reorders languages." Since
the simulation predicts ρ ≈ 0.99, a failure first triggers a check for broken runs (failed-run
rule, prereg §8) before anything is written.

---

## G1b: tokenizer agreement (reported, not a gate)

Spearman's ρ between seed-averaged rankings under byte-level BPE (tokenizer A) and raw bytes
(tokenizer B).

**High agreement (ρ ≥ 0.90).** "Rankings under byte-level byte-pair encoding (BPE) and under raw
bytes agreed closely (ρ = ⟨rho⟩), so the language differences are not an artefact of the subword
vocabulary." Headline: none; this is a robustness statement.

**Moderate or low agreement (ρ < 0.90).** "Rankings under BPE and raw bytes agreed only moderately
(ρ = ⟨rho⟩). The languages that moved most were ⟨list⟩, ⟨describe: e.g. unsegmented or
multi-byte scripts⟩. This is a finding about tokenization, not a gate failure: it means part of the
between-language spread depends on how text is segmented, which is what H2's secondary
(morphology × tokenizer) tests." Headline (exploratory): "Which tokenizer is used reorders
⟨n⟩ languages."

---

## G2: scale stability (gate, UN six)

Spearman's ρ between seed-averaged UN rankings at 5 MB and 500 MB over Arabic, Chinese, English,
French, Russian and Spanish; pass if ≥ 0.80. While 500 MB has seed 0 only, G2 uses seed-0 rankings,
reports no seed interval at 500 MB and is **provisional**; it is recomputed with 3 seeds and the
later verdict stands. The OpenSubtitles 10-language value (5 MB vs 15 MB) is reported beside it,
never pooled.

### Pass

**Results paragraph.** The ranking of the six UN languages was ⟨the same / nearly the same⟩ at 5 MB
and 500 MB of training text (Spearman ρ = ⟨rho⟩; registered threshold 0.80)⟨, provisional: the
500 MB tier has one seed so far⟩. With six languages ρ takes few values: two adjacent swaps give
0.89 and one swap two ranks apart gives 0.77. Over seed resamples at 5 MB ⟨and 50 MB⟩ the share of
draws passing was ⟨share⟩. On writing-residualized rankings ρ was ⟨rho_resid⟩ (reported, not a
gate). On the OpenSubtitles set (10 languages, subtitles aligned through English, so content
matching is looser), ρ between 5 MB and 15 MB was ⟨rho_os⟩ (secondary). The gate therefore does not
call for synthetic data on scale grounds.

**Abstract sentence.** Not used in the abstract unless the story needs it; if so: "Language
rankings at 5 MB and 500 MB of UN text agreed (ρ = ⟨rho⟩)."

**Headline claim.** "Across a 100× range of content-parallel UN data, the order of six languages
does not change." Does not license: "scale does not matter" (gaps between languages can grow while
the order stays fixed; report the gap trend from the scale section) or anything about SOV languages
(the UN six include none).

### Fail

**Results paragraph.** The UN ranking changed with scale: Spearman ρ between 5 MB and 500 MB was
⟨rho⟩, below the registered 0.80⟨, provisional on one seed at 500 MB⟩. ⟨Languages that moved and
by how many ranks.⟩ With six languages a single swap of two languages two ranks apart is enough to
fail, so we read this beside the 10-language OpenSubtitles set, where ρ was ⟨rho_os⟩: ⟨if
OpenSubtitles also drops: "the same reordering appears on a second corpus, so scale changes which
languages are easier"; if it does not: "the second corpus does not show it, so the UN failure may
reflect the coarseness of n = 6"⟩. Under the registered rule, a G2 failure calls for synthetic data
in about 20 languages, prioritizing verb-final and agglutinative ones.

**Abstract sentence.** "Language rankings on UN text changed between 5 MB and 500 MB (ρ = ⟨rho⟩),
so conclusions from small corpora may not transfer to larger ones."

**Headline claim.** "Scale reorders languages even with content held parallel." Licensed only if
the failure survives the 3-seed recomputation; while provisional, say "a provisional single-seed
comparison suggests".

---

## G3: translation noise (gate)

Share = between-translation variance / (between-translation + between-language variance), using
method-of-moments variance components, for 8 languages with a second translation (English, Spanish,
Hindi, Tamil, Vietnamese, Swahili, Mandarin, Indonesian); pass if < 0.20.

### Pass

**Results paragraph.** Differences between translations of the same language were small next to
differences between languages: for the 8 languages trained on a second translation, the
between-translation variance was ⟨share⟩ of the total (registered threshold 0.20; seed noise
removed as a variance component). The second translations differed from the first by ⟨range⟩ log₂
bits per verse, against a between-language standard deviation (SD) of ⟨sd⟩. The brief's version of
the check (share of variance explained by translation style) was ⟨eta⟩ (reported).

**Abstract sentence.** Optional: "Switching to a second translation of the same language moved
results far less than switching language (⟨share⟩ of variance)."

**Headline claim.** "Translation choice is a minor source of variance at this scale." Does not
license: "translation style has no effect" (8 languages; editions differ in age and literalness).

### Fail

**Results paragraph.** Translation choice mattered: for the 8 languages with a second translation,
between-translation variance was ⟨share⟩ of the total, above the registered 0.20. ⟨Which pairs
differ most, with edition years and style.⟩ Single-translation comparisons between languages in
this corpus therefore carry substantial translation noise, and under the registered rule the full
50-language synthetic corpus is generated. The H1–H3 results are still reported, with this
caveat.

**Abstract sentence.** "Two translations of the same language differed by ⟨share⟩ as much as
different languages did, so Bible comparisons partly reflect translators."

**Headline claim.** "On parallel Bible text, the translation is a large share of what looks like a
language effect." This would move the paper's weight entirely to the counterfactual arms (H1b, H2b,
H4), which hold the translation fixed.

---

## Gate outcome (the sentence in Results)

| Outcome | Sentence |
| --- | --- |
| All pass (expected) | "All three gate checks passed (G1a ρ = ⟨…⟩; G2 ρ = ⟨…⟩, ⟨provisional⟩; G3 share = ⟨…⟩), so the pre-registered synthetic corpus was not generated. Because G1a and G2 are dominated by orthographic length, their passing says that rankings are reproducible, not that they reflect grammar." |
| Only G2 fails | "G2 failed (ρ = ⟨…⟩), so the registered plan calls for synthetic data in about 20 languages. ⟨Generated / not yet generated at the time of writing; this version reports the Bible and UN arms only.⟩" |
| G1a or G3 fails | "⟨G1a / G3⟩ failed, so the registered plan calls for the full 50-language synthetic corpus. The H1–H3 results below are reported as registered but carry this caveat; the causal results (H1b, H2b, H4) do not depend on the cross-language arm." |
