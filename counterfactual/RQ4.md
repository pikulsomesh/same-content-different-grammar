# RQ4 design: engineered variants and the content-spec "51st language"

*Status: design, December 20, 2026. Everything in RQ4 is **exploratory** (brief section 12). The selection rule
and the list of variants below are fixed now, before any counterfactual result exists, so that RQ4 cannot turn
into a search over combinations. Code: `src/scdg/rq4/`, CLI `scripts/rq4_build.py`, config `configs/rq4.yaml`.*

RQ4 asks: does an engineered language variant, or a structured machine-readable representation, beat every
natural language when content is fixed? Two arms answer it.

## 1. The engineered English variant

**Idea.** Stack the single-feature changes that helped most in the counterfactual arm (RQ3) into one English
variant and test whether it is learned faster or better than English and than the other 49 languages.

**Candidate features.** Every transform in the counterfactual registry (`scdg.counterfactual.TRANSFORMS`:
clause order, adpositions, relative-clause order, head direction, gender, case, pronoun dropping) plus one
RQ4-only transform, `regularize_en`, which re-spells irregular inflection from the lemma
(went → goed, mice → mouses, better → gooder). Irregularity raises surprisal (Mayer Martins et al., ACL 2026),
so it is the obvious "machine-friendly" change that the RQ3 list lacks. It keeps lemma and features, so it is
information-preserving.

**Selection rule** (`compose.select_features`, fixed now):

1. Metric: for each held-out verse, the seed-mean area under the learning curve (bits per verse averaged over
   the 20 evaluation checkpoints), variant minus the parse-relinearize identity control. Learning speed is the
   metric because H4 predicts effects on speed even where final quality converges. Final bits are reported too.
   This deliberately differs from H4's confirmatory metric (AUC normalized by final bits): H4 asks whether
   *speed* changes even when the endpoint does not, so it factors the endpoint out; the engineered variant is
   meant to be better overall, so raw bits over the whole curve (speed and endpoint together) is the target.
2. A transform is *helpful* if the mean delta is negative and the one-sided 95% bootstrap upper bound (verses
   resampled, 2,000 draws, seed 0, one generator per transform seeded from 0 and a stable hash of its name) is
   below zero.
3. From each feature group (e.g. clause order: SVO/SOV/VSO) keep the single most helpful member.
4. The head-direction bundles are kept only if they beat the sum of their best parts.
5. Stack the kept transforms in one canonical order (`compose.CANONICAL_ORDER`): morphology first, while the
   tree is in base order, then pronoun dropping, then reorderings from most local to clause level.
6. If nothing is helpful, the engineered variant *is* the identity control, and that is the result.

**No double dipping.** Selection and evaluation must use different verses. Proposal: split the held-out Bible
books into *dev* books (selection) and *test* books (all reported numbers). This needs the Bible split to
reserve dev books; see Open decisions.

**Fixed comparison variants** (trained whatever RQ3 shows): `consistent_head_final` = case on nouns and
pronouns (`case_pron`) + head-final adpositions and relatives + SOV, shared with H4 prediction 2 and UN H1b (the
typologically harmonic verb-final language; the 2 × 2 word order × case cell typology predicts is easiest), and `regular_english` = `regularize_en` alone.

**Analysis.**

- Primary (causal, within corpus): engineered vs identity control on test verses, paired by verse, with seed
  confidence intervals, for both tokenizers.
- Additivity: observed engineered delta vs the sum of its parts' single-feature deltas. A gap means features
  interact; that is a finding in itself.
- Secondary (descriptive): rank of the engineered variant among all 50 Bible languages on test-verse bits.
  This comparison crosses translations, so translation differences are confounded with grammar; it is reported
  with that caveat and never as "beats every language" unless it beats every one outside the seed CIs.
- Bits per verse are content-normalized, so variants that lengthen text (case suffixes) are not penalized by
  length itself; tokens per verse are reported alongside.

**Risks.** Parser errors compound when transforms stack: report, per variant, the share of verses each transform
actually changed and hand-check 100 verses. BPE can absorb some morphology changes into merges, so the byte-level
control matters. A null result ("no engineered variant beats English") is publishable: differences in the wild
would then come from data, not grammar.

**Cost.** 3 variants × 3 seeds × 2 tokenizers = 18 Bible-arm runs (minutes each on GitHub runners). If the
synthetic or UN arm runs, repeat the selected variant only.

## 2. The content-spec "51st language"

**Sources.**

- If the decision gate triggers generation: the synthetic arm's JSON content specs, one spec per training
  document (`spec_language.serialize_spec`). Task fields and ids are stripped; they are not content.
- Otherwise (and in any case for the Bible arm): **parse-derived frames**. Bible verses have no specs, so
  `frames_from_sentence` derives one predicate-argument frame per clause from the English dependency parse:
  predicate lemma, roles (agent, theme, recipient, obliques keyed by adposition), time, negation, mood and clause
  links. This keeps who-did-what-to-whom and drops word order and inflection. It is English-lexicalized and
  parse-derived; the paper must say so and must not call it language-neutral.

**Formats.** `compact` (S-expression-like) and `json` (canonical minified). Both are trained, so the result
does not hinge on JSON punctuation.

**Why not raw surprisal.** A spec omits surface detail (determiners, inflection, word order), so it needs fewer
bits by construction. Comparing bits with natural languages would be meaningless.

**Primary comparison: role cloze on identical items.** For each test verse and each frame argument, build a
10-way choice: the true argument lemma plus 9 distractors of the same part of speech matched on training
frequency. The spec model scores the frame with each candidate in the slot; the English models (identity
control, engineered variants) score the verse with the word replaced by each candidate in the same inflected
form. Accuracy = share of items where the true candidate gets the lowest total bits. Every RQ4 arm is English-
lexicalized, so the items are identical across them. This measures how well each representation lets a small
model learn *who does what to whom*, which is the content a spec is meant to carry. Absolute accuracy will be
low at 1–3M parameters; differences matter.

**Secondary (synthetic arm only).** Answer the spec's `tasks.questions` as entity/event ids (spec model) or
text (language models, scored after the judge's spec extraction), and report the brief's chrF++ tasks for the
natural languages. This is the brief's "compare on task outputs".

**Cost.** 2 formats × 3 seeds × 2 tokenizers = 12 Bible runs.

## 3. Haitian Creole vs French

See [`haitian_creole_vs_french.md`](haitian_creole_vs_french.md): French, a "creolized French" control built
with the same counterfactual machinery, and Haitian Creole.

## Open decisions

1. **Dev books.** Reserve some held-out Bible books as a selection (dev) split, separate from test. Recommended.
2. **Pre-registration.** Register this selection rule and variant list in the pre-registration as an
   exploratory-but-fixed analysis, so the engineered variant cannot be re-chosen after results.
3. **head_final semantics.** This design assumes `head_final`/`head_initial` bundle adposition and
   relative-clause order but not clause order; adjust `compose.BUNDLES` if the counterfactual module defines
   them otherwise.
