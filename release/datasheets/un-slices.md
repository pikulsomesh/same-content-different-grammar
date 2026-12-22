# Datasheet: UN scale arm (UN Parallel Corpus v1.0, six-way slices)

Builder: `data/un/build_un_hosted.sh` (GitHub-hosted runner, used for the reported runs), or
`data/un/download_un6way.sh` then `python data/un/prepare_un_slices.py --src data/raw/un` (~4 GB download) · Docs: `data/un/README.md` · Arms: `un-5mb`, `un-50mb`, `un-500mb`

## Motivation

The Bible arm is small (about 1 MB per language). The scale arm asks whether language rankings change with 5×,
50× and 500× more content-aligned text (gate G2), using the largest public corpus in which the same sentences
exist in several languages.

## Composition

- **Source corpus.** United Nations Parallel Corpus v1.0, six-way aligned subcorpus: 86,307 documents,
  11,365,709 aligned lines, 334,953,817 English tokens, in Arabic (`arb`), Chinese (`cmn`), English (`eng`),
  French (`fra`), Russian (`rus`) and Spanish (`spa`).
- **Instances.** Aligned sentences (lines); line *k* of a split is the same sentence in all six languages.
- **Splits.** Held-out documents are drawn first and shared by every slice and language: test ≈ 2 MB and
  valid ≈ 1 MB of English text, whole documents only. Training slices are nested prefixes of a random document
  order (seed `20261220`): 5 MB ⊂ 50 MB ⊂ 500 MB, measured in English UTF-8 bytes (1 MB = 10^6 bytes). The
  other languages' sizes follow from their byte premium and are recorded per language in `manifest.json`.
- **Counterfactual English on UN text.** `eng-cf-identity`, `eng-cf-xov` (H1b primary), `eng-cf-sov`,
  `eng-cf-consistent_head_final`, the graded `eng-cf-localshuffle` controls (all, 25% and 10% of sentences) and
  `eng-cf-parsenoise` are rewrites of the English slices; see
  [counterfactual-variants.md](counterfactual-variants.md).
- **Domain and known biases.** UN parliamentary, administrative and legal documents: formal register, narrow
  topics, many recurring formulas. Lines are aligned to English source documents, so the other five sides are
  mostly translations from English ("translationese" in five languages, not six). The set has no verb-final
  and no agglutinative language; it cannot test H1 or H2 on its own (the OpenSubtitles set adds them).
- **Sensitive content.** Names of public officials, states and organizations in official records; descriptions
  of conflicts and human-rights cases. No private individuals' data were sought.
- **Exact sizes** (lines, bytes, characters and SHA-256 per language and split) are in
  `data/processed/un/manifest.json`, written by the build. It is not committed yet; each reported run records
  the SHA-256 of the data it trained and was scored on in its `meta.json` (`data_sha256`).

## Collection process

Downloaded as the four official archive parts `UNv1.0.6way.tar.gz.00`–`.03` from the UN DGACM corpus page.
No registration. The reported slices were built on GitHub-hosted runners.

## Preprocessing

Unicode NFC, whitespace runs collapsed, no lowercasing or tokenization. A whole six-way row is dropped if any
side is empty or longer than 2,000 characters, or if its English line repeats an earlier one (keeps the first;
removes boilerplate such as "Agenda item 3" and stops held-out lines reappearing in training). A length-ratio
filter exists (`--max-ratio`) but is off. Filter counts are in the manifest. Line order within a file follows
the corpus; the trainer shuffles.

## Uses

Intended for the scale comparison (G2) among the six UN languages and the H1b/positive-control runs. Not
compared directly with OpenSubtitles or Bible numbers (different content). Not suitable for training deployed
systems.

## Distribution

Text not redistributed (terms: free use; acknowledge the United Nations as the source; cite Ziemski,
Junczys-Dowmunt & Pouliquen, LREC 2016). Weights: CC BY 4.0, with that acknowledgement in every model card.
Metrics: CC BY 4.0. The slice manifest (sizes and hashes, no text) is to be released with the results.

## Maintenance

Maintained by the study author. Open choices (official UN dev/test sets as an extra evaluation; English-only vs
six-way de-duplication key) are tracked in `data/un/README.md` and, once frozen, in the pre-registration.
UN 500 MB runs one seed first; seeds 1–2 are planned later.
