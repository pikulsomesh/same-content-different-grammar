# Counterfactual transforms

Deterministic single-feature rewrites of a parsed base corpus (brief section 12). English is the
subject-verb-object (SVO) base and Hindi the subject-object-verb (SOV) base. Each transform changes
one typological feature and nothing else, so a difference in learning curves between a variant and
its control can be attributed to that feature.

Code: [`src/scdg/counterfactual/`](../src/scdg/counterfactual). Tests: `tests/counterfactual/`.

## Pipeline

```bash
# 1. dependency-parse the processed Bible text (slow step; shardable with --shard k/n)
python -m scdg.counterfactual.parse --lang eng --src data/processed/bible/eng --out data/processed/conllu/bible/eng
python -m scdg.counterfactual.parse --lang hin --src data/processed/bible/hin --out data/processed/conllu/bible/hin

# 2. write every variant in the Bible data contract
python -m scdg.counterfactual.build --lang eng --src data/processed/bible/eng \
    --parsed data/processed/conllu/bible/eng --out-root data/processed/bible
python -m scdg.counterfactual.build --lang hin --src data/processed/bible/hin \
    --parsed data/processed/conllu/bible/hin --out-root data/processed/bible

# 3. optional: behaviour on gold treebank trees (no parser errors)
python scripts/cf_ud_check.py
```

Parsing uses [Stanza](https://stanfordnlp.github.io/stanza/) (Qi et al. 2020; `pip install stanza`),
trained on the Universal Dependencies (UD) English EWT and Hindi HDTB treebanks. Models download
from Hugging Face on first use. The transforms themselves are pure Python with no dependencies.

Each variant lands in `data/processed/bible/<lang>-cf-<variant>/` with `train.txt`, `dev.txt`, `test.txt`,
every `<split>_ids.txt` (copied, so line *i* is still the same verse) and `cf_stats.json` (lines changed,
bytes, words). **The control for every variant is `<lang>-cf-identity`** (parsed and re-rendered,
no change), not the raw source, so that any spacing or tokenization artifact of the pipeline is
shared by both sides of the comparison.

## Variants

| Directory | Feature | What changes |
| --- | --- | --- |
| `eng-cf-identity` | control | nothing (parse + render) |
| `eng-cf-sov`, `eng-cf-vso` | core argument order (WALS 81A) | subject, object and verb blocks of every clause permuted; everything else keeps English order |
| `eng-cf-postpositions` | adposition order (85A) | prepositions move to the end of their phrase |
| `eng-cf-relcl_pre` | relative clause order (90A) | relative clauses move before the noun |
| `eng-cf-head_final` | adposition + relative clause order | postpositions + prenominal relative clauses (genitive and adjective order unchanged) |
| `eng-cf-gender_add` | artificial grammatical gender (30A, 31A) | hash-assigned noun classes; agreement suffixes on adjectives and verbs |
| `eng-cf-case` | case marking (49A) | overt NP case on subject, object and indirect-object noun heads, added to English's existing pronoun case |
| `eng-cf-case_pron` | case marking (**confirmatory for H4**) | as `case`, and pronouns take the role suffix too (one case system) |
| `eng-cf-sov_case_pron` | core argument order × case | the 2 × 2 cell with the confirmatory case transform |
| `eng-cf-consistent_head_final` | consistent head-final order | `case` + `head_final` + `sov` (the UN/RQ4 stack); H4 signed prediction 2 compares it with `eng-cf-sov` |
| `eng-cf-sov_case`, `eng-cf-vso_case` | core argument order × case | 2 × 2 with identity, sov, case |
| `eng-cf-consistent_head_final` | harmonic head-final bundle (H4 prediction 2) | `case_pron` + postpositions + prenominal relatives + SOV; the same stack as RQ4's fixed variant and the UN H1b secondary |
| `eng-cf-xov` | verb-final order (X-O-V; H1b primary, also built for the Bible arm) | in every clause, objects, obliques, adverbials and clausal complements precede a clause-final verb complex (S X O aux neg V); prepositions kept; conjuncts and punctuation stay after the verb |
| `eng-cf-prodrop` | maximal pro-drop (101A) | upper bound: every personal subject pronoun deleted (natural pro-drop is discourse-conditioned) |
| `hin-cf-identity` | control | nothing |
| `hin-cf-svo`, `hin-cf-vso` | core argument order | as above |
| `hin-cf-prepositions` | adposition order | postpositions move to the start of their phrase |
| `hin-cf-relcl_post` | relative clause order | prenominal relative clauses move after the noun (weak: ~2% of sentences) |
| `hin-cf-head_initial` | adposition + relative clause order | prepositions + postnominal relative clauses (genitive and adjective order unchanged) |
| `hin-cf-gender_remove` | gender | feminine agreement forms replaced by masculine ones |
| `hin-cf-prodrop` | maximal pro-drop | upper bound: every remaining personal subject pronoun deleted |
| `hin-cf-romanize` | writing system | Devanagari → Latin (ISO 15919 letters), spelling-faithful and lossless (round-trip checked in the build) |
| `vie-cf-notone` | written tone | tone marks stripped (no parse; control = `vie`) |
| `hin-cf-ipa` | writing system | Devanagari → approximate broad phonemic IPA (rule-based schwa deletion) |
| `tur-cf-identity` | control | nothing (parse + render) |
| `tur-cf-fusionalize` | morphological type (H2b) | noun and finite-verb suffix chains → one portmanteau ending per feature bundle |
| `tur-cf-flexive` | flexive fusional morphology (second review R1-2) | as `fusionalize`, but every noun and verb stem belongs (by a hash of the written stem) to one of 3 inflection classes, each with its own bijective ending table drawn from the same 440 rare endings as `fusionalize`; the same ending means different bundles in different classes. The class is keyed on the stem rather than the parser's lemma so one stem always has one class and the text decodes word by word (`fusion.defuse_flexive`: stem = word minus its 3-letter ending) | The build records `flexive_lossless` in cf_stats.json (pre-registration PR 103).

All transforms are also available individually and composably (`scdg.counterfactual.TRANSFORMS`,
`apply(sent, ["sov", "case"])`), for the RQ4 engineered variant.

## What the labels claim (after linguist review, Dec 21)

Two linguists reviewed these transforms (packet questions Q24–Q31). Where they agreed, the labels
above were narrowed so the paper never claims more than the rewrite does:

- **Core argument order, not "SOV English".** `sov`, `vso` and `svo` permute only the S, O and V
  blocks; adpositions, modifiers and adverbials keep the base order. Relinearized English is a
  harmonically mismatched language, not a natural verb-final one.
- **Adposition + relative clause order, not full head direction.** `head_final` / `head_initial`
  do not move genitives or adjectives, which also pattern with head direction.
- **Case marking adds overt noun-phrase case to English's existing pronoun case**, so English
  `case` is a mixed system (suffixed noun heads, suppletive pronouns).
- **Gender added to English is artificial grammatical gender** (hash-assigned classes).
- **Maximal pro-drop.** `prodrop` deletes every personal subject pronoun. It is an upper bound,
  not natural, discourse-conditioned pro-drop.
- **Approximate broad phonemic IPA.** Schwa deletion is rule-based and misses some Sanskrit
  loans, compounds and morpheme boundaries.
- **Hindi relative clauses are a weak manipulation** (about 2% of sentences; correlatives are
  out of scope), with correspondingly low power.

Changes made from the reconciled review:

- **Q27:** `case` stays head-noun only ("overt NP case added to existing pronoun case") and is
  exploratory. `eng-cf-case_pron` is the confirmatory H4 case transform (prereg/DEVIATIONS.md): it
  puts pronouns in the same system: object pronouns are reset to
  the nominative stem and take the role suffix (him → he-ri, them → they-ri).
- **Q28:** agreement now covers **every** auxiliary and copula, the main verb and predicative
  adjectives of each clause with a recoverable subject (its own; the first conjunct's, for
  coordinated verbs; the modified noun, for relative clauses with a relative-pronoun subject).
  A unit test checks every finite verbal element of the fixtures.
- **Q29:** Hindi gender removal is audited on every build (`gender_remove_audit` in
  `cf_stats.json`): residual feminine-looking agreement forms by lemma, forms kept as invariant,
  and के produced for a singular direct noun. The invariance exception now needs at least two
  masculine tags (single tags were tagging errors), and a corpus answer that still looks feminine
  is trusted only if the form is genuinely invariant. On the HDTB dev set: 1,981 agreement
  targets, 3 residual (all दिखाई in the invariant light verb दिखाई देना), 0 के from singular direct.
- **Q34:** `vie-cf-notone` (the five tone marks stripped, vowel-quality marks kept) is built
  without a parse by `python -m scdg.counterfactual.textvariants`; its control is `vie`.
- **Q33:** romanized Arabic is built losslessly (round-trip tested) as `arb-latn` by
  `src/scdg/arabic_translit.py`, not here.
- Not done (optional per review): a recoverable-subjects-only pro-drop variant.

## Exact rules

**Clause order.** For every clause head (a verb, or a predicate with a copula, or any word with a
subject or object), dependents are grouped into S (`nsubj`, `csubj`), O (`obj`, `iobj`; for copular
clauses the predicate nominal with its own modifiers) and V (the head with `aux`, `cop`,
`compound:prt`, negation, Hindi conjunct-verb `compound`, and postpositions after a Hindi verbal
noun). The S, O and V blocks are put in the target order. Material before the first block and after
the last stays where it was; material in between travels with a neighbouring block (case, mark and
cc forward, everything else backward). Relative and interrogative pronouns stay clause-initial.
After Ravfogel, Goldberg & Linzen (2019).

**Adposition order.** `case` dependents tagged ADP move, as one block, to the end of their phrase
(before trailing punctuation) or to its start. English possessive *'s* is not an adposition and
stays.

**Relative clauses.** `acl:relcl` subtrees move to the start of their noun phrase (after any
adposition) or right after it.

**Case (English).** The head noun (NOUN, PROPN) of a subject takes `-ka`, of an object `-ri`, of an
indirect object `-mu`; coordinated nouns share the first conjunct's role. Pronouns are untouched
(English already marks case on them).

**Gender added (English).** Nouns get a class: natural gender for a short list of sex-specific
nouns (king, woman, ...) and pronouns (he, she), otherwise a fixed hash of the lemma (about half and
half). Attributive adjectives take `-o` (masculine) or `-a` (feminine) after their noun; in each
clause with a subject, the first auxiliary or copula (or the main verb if there is none) and a
predicative adjective take the subject's suffix. Subjects with no gender (I, you, they, clauses)
take the masculine default, as in many gendered languages.

**Gender removed (Hindi).** Feminine agreement forms of verbs, auxiliaries, adjectives,
possessives, ordinals and the genitive का/की/के become masculine. Verb forms come from the
training corpus (most frequent masculine form with the same lemma and other features) with a rule
fallback (ी→ा/े, ीं→े, ई→या/ए, irregular दी→दिया, ली→लिया, की→किया, गई→गया, हुई→हुआ). For adjectives,
possessives and the genitive, the -ā/-ē choice follows the number and case of the noun they agree
with; compound postpositions (की ओर) take के. Forms attested as masculine at least 25% of the time
(invariant adjectives like पापी) are left alone. Nouns keep their lexical gender.

**Pro-drop.** Personal subject pronouns (`nsubj`, PronType=Prs) are deleted with any attached
case marker (उसने, उस ने). Expletives, relative, interrogative, indefinite and reflexive pronouns,
and pronouns with other dependents ("he and I") stay.

**Script (Hindi).** `romanize` is a lossless ISO 15919 transliteration that keeps the inherent
vowel (परमेश्वर → paramēśvara). ISO 15919's diaeresis marks hiatus (कइ kaï vs कै kai, कउआ kaüā vs
कौआ kauā) and its separator ":" splits a bare consonant from a following vowel or aspirating h (क्ह
k:ha vs ख kha). । and ॥ become "|" and "‖" (the Bible also uses ASCII "."); Devanagari digits,
ZWJ/ZWNJ and stray virama or nukta are kept. `script.deromanize` inverts it, and the build counts
lines that do not round-trip (`lines_not_round_tripping` in `cf_stats.json`) and fails if any do
(0 of 41,900 lines of the hincv source). `ipa` is broad phonemic IPA with word-final and V C _ C V
schwa deletion (Ohala 1983; Choudhury, Basu & Sarkar 2004), homorganic nasals for anusvara before
stops and nasalized vowels otherwise (परमेश्वर → pərmeːʃʋər); it turns । and ॥ into "." and
Devanagari digits into ASCII.

**Fusionalize (Turkish, prereg H2b).** Code: `fusion.py`; check: `scripts/tur_fusion_check.py`
(workflow **Turkish fusion check (H2b)**). Turkish strings one suffix per meaning; the transform
replaces each inflectional chain with one invented ending chosen by the whole feature bundle, as
in a fusional language, and changes nothing else.

- *Nouns* (NOUN, PROPN; bundle from the parser's `Number`, `Person[psor]`/`Number[psor]`, `Case`):
  number + possessor + case, 111 bundles (`ev-ler-imiz-de` → `ev` + ending(Plur, 1pl, Loc)). The
  zero-marked singular nominative stays unmarked. Proper-name suffixes after an apostrophe are fused
  after it (`İsa'nın` → `İsa'` + ending).
- *Finite verbs* (VERB with `Person`; participles, converbs and verbal nouns are out of scope):
  tense/aspect/mood + copula (past, evidential, conditional, `-DIr`) + person/number, 329 bundles
  (`gel-iyor-du-m` → `gel` + ending). Voice, ability and negation stay in the stem; the negative
  aorist `-mAz` is its own cell, and the aorist's lexical `-Ar`/`-Ir`/`-r` classes are separate
  cells, like conjugation classes. A past copula that the treebank splits off as an AUX word
  (`geliyor` + `du`) is merged into the verb.
- *The table* is fixed and bijective: every bundle gets its own CVC ending whose vowel is an
  archiphoneme (`A` = a/e, `I` = ı/i/u/ü) that harmonizes with the stem, so vowel harmony, a
  separate feature, is untouched. All endings have three letters (a suffix code) and none is a
  Turkish suffix; the order of endings (`_fusion_table.py`) was frozen once, rarest word-final
  trigram first over UD Turkish and the Turkish Bible.
- *Information preserving*: a chain is fused only if regenerating it from stem + bundle with
  Turkish morphophonology (harmony, d/t and c/ç assimilation, y/n/s buffers, k → ğ) gives back the
  exact letters, so `fusion.defuse` restores every fused word. The verb stem must be the lemma plus
  voice/ability/negation material; otherwise the word is left as it was and counted as uncovered.
  The build writes coverage, round-trip errors and two type-level injectivity counts (fused types
  with several sources; fused types that also occur unchanged) to `cf_stats.json` under `fusion`;
  the build fails if any of the three is non-zero in any split.
- *Known leaks*: stem allomorphs that the chain conditioned remain (`kitab-` before a vowel-initial
  suffix, `başl-` before `-Iyor`), so the stem still carries a little of what the ending encodes.

On gold UD Turkish test trees (`python scripts/tur_fusion_check.py`): IMST (1,100 sentences)
fuses 96.7% of in-scope nouns and 98.8% of finite verbs; BOUN (979) 93.1% and 86.2% (BOUN
lemmatizes derived verbs to their noun root and tags some nominal predicates VERB). Round-trip
errors 0, ambiguous output types 0 on both. The surface-derived tense/aspect/mood agrees with the
gold features for 99.6% (IMST) and 95.7% (BOUN) of fused verbs. Parse-and-render reproduces the
treebank text for 99.9% / 99.2% of sentences.

Pinned Stanza (IMST models) on the same test sets, gold tokens given: UPOS accuracy on gold
nouns/proper nouns/verbs 97.1% (IMST) / 86.9% (BOUN); `Case`, `Number`, `Person` and possessor
features all correct 92.8% / 81.9%. Of the tokens the transform changes on either parse, 83.1% /
76.2% get the same fused form from the Stanza parse as from the gold tree. On the Stanza-parsed Turkish Bible (workflow run 50708227261)
the transform fuses 89.9% of in-scope nouns and 95.1% of finite verbs in train (90.0% / 93.3% in
test), with 0 round-trip errors and 0 ambiguous output types; it changes 5,879 of 5,909 train
verses. Full numbers: artifact `tur-fusion-report`, also printed in the job log.

## Parser accuracy and gold-vs-parsed agreement

Gold trees isolate transform behaviour; the corpora are built from Stanza parses. `python -m
scdg.counterfactual.parser_check` (workflow **Counterfactual parser check**, dispatch only, one job) re-parses the
UD dev sets with the pinned Stanza on gold tokens and reports UPOS/UAS/LAS and, per variant, coverage on gold and
on parsed trees plus *agreement*: the share of sentences whose output from the parsed tree equals the output from
the gold tree (also restricted to sentences the variant changes). Gold tokenization makes these upper bounds.
Full table: [results/counterfactual/ud_parser_check.md](../results/counterfactual/ud_parser_check.md)
(run 50716048187, Stanza 1.15.1, UD r2.15 dev). Parser accuracy: English EWT UPOS 96.8%, UAS 90.9%, LAS 88.3%
(25,149 words); Hindi HDTB UPOS 97.9%, UAS 95.7%, LAS 92.9% (35,217 words).

| Variant | Coverage EWT (gold / parsed) | Agreement EWT (all / changed) | Coverage HDTB (gold / parsed) | Agreement HDTB (all / changed) |
| --- | --- | --- | --- | --- |
| sov / svo | 59.0 / 59.5 | 83.1 / 73.9 | 74.9 / 72.6 | 70.2 / 63.6 |
| xov (H1b primary) | 69.4 / 69.6 | 78.5 / 70.2 | n/a | n/a |
| vso | 61.0 / 60.9 | 89.0 / 83.0 | 97.0 / 96.6 | 68.1 / 67.6 |
| postpositions / prepositions | 49.4 / 50.0 | 89.4 / 80.1 | 96.7 / 96.7 | 81.4 / 80.8 |
| relcl_pre / relcl_post | 9.6 / 10.2 | 96.1 / 71.9 | 2.0 / 2.5 | 99.0 / 81.8 |
| head_final / head_initial | 51.4 / 52.1 | 87.3 / 77.0 | 96.8 / 96.9 | 80.7 / 80.1 |
| gender_add / gender_remove | 73.7 / 73.4 | 86.5 / 82.3 | 56.8 / 56.9 | 94.5 / 90.8 |
| case (nouns only) | 51.2 / 51.3 | 91.2 / 85.5 | n/a | n/a |
| case_pron (confirmatory H4) | 68.4 / 68.2 | 88.7 / 84.4 | n/a | n/a |
| sov_case_pron | 69.0 / 69.0 | 78.7 / 70.1 | n/a | n/a |
| consistent_head_final | 74.9 / 75.0 | 73.2 / 64.8 | n/a | n/a |
| prodrop | 37.9 / 38.1 | 98.4 / 97.2 | 19.7 / 19.3 | 98.3 / 93.6 |
| romanize, ipa | n/a | n/a | 100 / 100 | 100 / 100 |

Coverage on parsed trees matches gold within 2.3 points everywhere, so parser errors do not bias how much of
the corpus a transform touches. Agreement is a strict whole-sentence exact match: one misattached dependent
anywhere moves a word and counts the sentence as different. Reorderings, which depend on every attachment,
agree least (Hindi clause order about 2/3 of sentences, English 70-83% of changed sentences, the stacked
consistent_head_final 65%); local morphology (case, gender, pro-drop) agrees on 82-97% of changed sentences.
The H1b primary xov agrees on 70.2% of changed sentences (78.5% of all), just above the registered 70% bar
for staying primary. Its disagreement over all sentences, 21.5% (coverage x (1 - agreement on changed) =
20.7%), sets the parse-noise control: `eng-cf-parsenoise` swaps two constituents in 21.4% of UD EWT dev
sentences. Each sentence is parsed once and every variant of a
language reads the same parse, so errors are deterministic and shared across variants; they make each variant a
slightly noisier instance of its intended grammar rather than adding run-to-run randomness.
Gold tokenization makes these upper bounds for the Bible and UN pipelines.

**Torch pin.** Stanza ships legacy-format (non-zip) checkpoints and loads them with `torch.load(weights_only=True)`;
torch 2.16 refuses that combination ("not in the zipfile format"). Parse jobs pin `torch==2.9.1`.

## UN English scale counterfactual (prereg H1b)

Same parser (Stanza pinned to 1.15.1 in `pyproject.toml`), same transforms and same rendering code
as the Bible variants, applied to the nested UN English slices from `data/un/prepare_un_slices.py`.

| Directory (under `data/processed/un/`) | Transforms | Role |
| --- | --- | --- |
| `eng-cf-identity` | none (parse + render) | control |
| `eng-cf-xov` | `verb_final` (X-O-V: everything but conjuncts and punctuation before a clause-final verb) | **confirmatory H1b variant** (second review C1); stays primary only if UD agreement on changed sentences ≥ 70%, else `sov` is primary |
| `eng-cf-sov` | `sov` (core argument order, S-O-V-X: obliques stay after the verb) | secondary; H4 prediction 1 |
| `eng-cf-consistent_head_final` | `case_pron`, `head_final`, `sov` (RQ4's fixed stack) | secondary |
| `eng-cf-localshuffle` | `localshuffle`: words shuffled within fixed 3-word windows, one seed for every sentence (Kallini et al. 2024 style, word-level) | positive control (reviewer C4), dose p = 1 |
| `eng-cf-localshuffle_p25`, `eng-cf-localshuffle_p10` | the same shuffle on a share p = 0.25 / 0.10 of sentences, chosen by a salted SHA-256 of the sentence's words (nested: every p10 sentence is also shuffled at p25) | graded positive control (second review C2): trained at 5 and 50 MB, p25 at 500 MB if compute allows |
| `eng-cf-parsenoise` | identity text where a hash-chosen share of sentences gets one swap of two sibling constituents (head and pair from a hash-seeded RNG among heads with ≥ 2 non-punctuation dependents) | parse-noise control (second review C3): share set to the xov parser disagreement on UD EWT dev (`impossible.PARSE_NOISE_RATE`); trained at 5 and 50 MB; also built in the Bible arm as an exploratory, unregistered check of the reorder costs (5 BPE seeds) |

Each directory holds `train_5MB.txt`, `train_50MB.txt`, `train_500MB.txt`, `valid.txt` and `test.txt`
in the same line order as `data/processed/un/en/`, so `ids/<split>.tsv` still applies. Only the 500 MB
slice and the held-out splits are parsed; the 5 and 50 MB files are picked out of the 500 MB stream by
source line, so a sentence is rendered identically at every size. `cf_stats.json` gives the share of
sentences changed per size; `eng-cf-handcheck/<split>.tsv` holds a seeded sample of 100 sentences per
size (source, identity, each variant, empty `ok_*` columns) for the registered hand check.

```bash
# Mac Mini (4 parallel parse shards, resumable)
scripts/launch/build_un_cf.sh data/processed/un 4
# or hosted runners: Actions -> "UN counterfactual (H1b)" -> Run workflow (48 shards, 12 at a time);
# rebuild without re-parsing: same workflow with parse_run_id=<earlier run id>
# artifacts: un-eng-cf-variants (tar.gz of the three directories) and un-eng-cf-report (stats, hand-check, manifest)
```

## Known limitations

- **Parser errors become transform errors.** Bible text is out of domain for EWT/HDTB models.
  Compare gold-tree and parsed-tree outputs on the UD sets before trusting small effects.
- **Hindi relative clauses** are mostly correlative (जो ... वह) rather than `acl:relcl`, so
  `hin-cf-relcl_post` changes few verses. Treat it as a weak manipulation.
- **Hindi pro-drop "off"** (inserting dropped subjects) was tried and dropped: on HDTB most
  subject-less clauses are existential, passive, dative-subject or light-verb clauses where no
  pronoun is missing, so insertion was usually wrong. Hindi gets "more pro-drop" instead.
- **Schwa deletion** is rule-based and gets some compounds and loanwords wrong; the IPA variant is
  approximate broad phonemic transcription.
- **English gender** is assigned per lemma, so it is consistent but semantically arbitrary for
  most nouns, which matches many real gender systems but not all.
- Clause reordering leaves sentence-level adverbials and trailing obliques in place; it changes the
  relative order of S, O and V only.

## RQ4 (exploratory)

- [RQ4.md](RQ4.md): the engineered English variant (pre-registered selection rule and stacking order) and the
  content-spec "51st language". Code in `src/scdg/rq4/`, CLI `scripts/rq4_build.py`, config `configs/rq4.yaml`.
- [haitian_creole_vs_french.md](haitian_creole_vs_french.md): French vs "creolized French" vs Haitian Creole.
