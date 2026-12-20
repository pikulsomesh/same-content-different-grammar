# Haitian Creole vs French: comparison plan (RQ4, exploratory)

*Status: plan, December 20, 2026. Code: `scdg.rq4.morph` (`fr_*` transforms, `CREOLE_LADDER`).*

## Question

Haitian Creole (HC) has mostly French-derived vocabulary but a largely analytic grammar: invariant nouns,
adjectives and pronouns, preverbal tense-mood-aspect (TMA) particles, a postposed definite determiner, single
preverbal negation, no gender. Comparing HC with French is the closest natural test of "simplified grammar on
shared vocabulary", which is what RQ4 asks about. But a raw HC vs French comparison changes much more than
grammar: a different translation, a phonemic orthography (HC) against a deep one (French), and lexical drift.

## Design: three corpora, one ladder

| Corpus | Grammar | Vocabulary and spelling | Translation |
| --- | --- | --- | --- |
| French (natural) | French | French | French Bible |
| **Creolized French** (constructed) | HC-like | French | Same French Bible |
| Haitian Creole (natural) | HC | HC | HC Bible |

- **French → creolized French** isolates grammar: same verses, same translation, same words and spelling. This is
  the causal part.
- **Creolized French → HC** bundles everything else: orthography, lexical drift, translation. Descriptive only.
- **The ladder.** Creolized French is five single-feature steps, each also trained alone, so the effect can be
  attributed to a feature:

| Step | Change (HC model) | Example |
| --- | --- | --- |
| `fr_invariant_np` | Nouns/adjectives uninflected; postposed definite `là`/`eux` (HC *la*/*yo*); possessor after noun | les petites filles → petit fille eux |
| `fr_pronouns` | One pronoun form per person (moi, toi, lui, nous, vous, eux); object pronouns after the verb | il l'a vu → lui a vu lui |
| `fr_zero_copula` | No present-tense copula before adjectives | elle est grande → elle grande |
| `fr_verb_tma` | Verb = infinitive; TMA particles `té` (past), `té après` (imperfect), `va` (future), `té va` (conditional) | chantaient → té après chanter |
| `fr_negation` | Single preverbal `pas`, no `ne` | il ne mange pas → il pas manger |

Full ladder on "Il ne l'a pas mangé." gives "Lui pas té manger lui." (HC: *Li pa t manje l.*) The transforms use
French-derived forms on purpose (té < été, après > *ap*, eux > *yo*) so vocabulary stays French. They
approximate HC grammar; they are not a model of it. A linguist should review the step list before runs.

## Data (eBible metadata checked December 20, 2026)

| Code | Translation | Status | Verses (OT / NT) |
| --- | --- | --- | --- |
| `hat` | Haitian Creole Bible 1985 | public domain | 23,145 / 7,957 |
| `hatbsa` | Haitian Creole Bible 2023 | © 2017–2023 Ron Smith, redistributable | 23,145 / 7,958 |
| `fraLSG` | Louis Segond 1910 | public domain | 23,211 / 7,959 |
| `fra_fob` | Ostervald | public domain | 23,149 / 7,958 |
| `frasbl` | Free Holy Bible for the World | public domain | 23,145 / 7,958 |
| `francl` | néo-Crampon Libre | © 2022 Fraternité de Tibériade, redistributable | 23,487 / 7,957 |

Source: [eBible translations.csv](https://github.com/BibleNLP/ebible/blob/main/metadata/translations.csv). Use
whichever French and HC translations the 50-language selection picks, so the RQ4 runs reuse the main arm's
French and HC models. Record translation style for both; a literal 1910 French against a modern HC would add a
style confound to the descriptive half of the comparison.

## Pipeline

1. Parse the French Bible once with Stanza (UD French-GSD model), keeping verse order; store CoNLL-U (not
   committed; rebuilt by script).
2. `python scripts/rq4_build.py variant --conllu fr.conllu --pipeline creole --out fr_creole.txt` for the full
   ladder; one run per single step for the ablations.
3. Report per step the share of verses changed, and hand-check 50 verses per step.
4. Train with the frozen Bible recipe, 3 seeds × 2 tokenizers.

## Metrics and expectations

Test-verse bits and learning-curve AUC (the main arm's metrics), paired by verse.
Exploratory expectations, stated now: with BPE, creolized French is learned faster than French (fewer word
types); with byte-level input the gap shrinks (the H2 logic). HC vs creolized French will differ mainly through
orthography (phonemic spelling usually means fewer bytes per word), which byte premium measures.

Extra descriptive measure: the share of HC word types with a close French source (normalized edit distance to
the French lemma list), to quantify "shared vocabulary".

## Cost

Full ladder + 5 single steps = 6 corpora × 3 seeds × 2 tokenizers = 36 Bible-arm runs (minutes each). French
and HC themselves are already in the 50-language arm.

## Risks

- Parser errors on archaic French (especially if the 1910 Segond is used). Check on 50 verses.
- Multiword tokens (du = de + le, au = à + le): after `fr_invariant_np` removes the article, the preposition
  remains (du livre → de livre là), which is the intended result; the rendering of untouched multiword tokens
  depends on the counterfactual module's renderer.
- Reviewers may object that creolized French is not HC. That is the point of the design: it isolates the
  grammar part of the HC–French difference; the remainder is reported, not explained.
