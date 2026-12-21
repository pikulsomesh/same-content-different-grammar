# Datasheet: OpenSubtitles scale set (10-way English pivot)

Builder: `data/nway/build_opensubs.sh` (Mac Mini) or `build_opensubs_hosted.sh` (GitHub-hosted runner) ·
Docs: `data/nway/README.md` · Languages: `data/nway/opensubs_langs.csv` · Arms: `os-5mb`, `os-smax`

## Motivation

The six UN languages include no verb-final and no agglutinative language. This set adds Turkish and Persian
(verb-final) and Hungarian and Finnish (agglutinative) to the six UN languages, all on one shared body of
content, so the secondary scale comparison (G2) covers the typological contrasts that H1 and H2 are about.

## Composition

- **Languages (10).** `eng fra spa arb rus cmn tur pes hun fin`.
- **Instances.** Subtitle lines; line *k* is the same line in all ten languages, found by pivoting each
  English-paired bitext through the shared English side. Ids are `<movie>#<row>`.
- **Splits** (measured in English UTF-8 bytes): test 1 MB (32,581 lines from 514 movies), dev 0.5 MB
  (15,728 lines), identical for both arms; training slices 5 MB (`os-5mb`, 135,802 lines) and S_max = 15 MB
  (`os-smax`, 410,874 lines), nested. The 10-way overlap is about 19.7 MB of English, which caps S_max.
- **Leak filter.** A training row is dropped if its text in *any* language matches a held-out line of that
  language after case folding and removing punctuation. This dropped 171,057 of 632,706 rows (27%), mostly
  short common lines ("Thank you."), which skews training toward longer lines; the paper reports it.
- **Domain and known biases.** Film and TV subtitles: short, conversational, often informal; many are
  translations (frequently from English) of varying quality; alignment is automatic, so some pairs are loose.
  Content includes profanity, violence and sexual references as in the source films.
- **Sensitive content.** Character names and fictional dialogue; subtitles may occasionally contain uploader
  signatures or credits.

## Collection process

OPUS OpenSubtitles v2018 English-paired Moses files (Lison & Tiedemann, LREC 2016; Lison, Tiedemann &
Kouylekov, LREC 2018), downloaded from OPUS object storage by `download_opus_moses.sh` on the Mac Mini or a
hosted runner (cloud containers cannot reach OPUS). Built December 21, 2026.

## Preprocessing

Pivot to a 10-way corpus (`build_pivot_nway.py`), then the UN slicer unchanged (`prepare_un_slices.py`: NFC,
whitespace collapsed, row filters, nested slices), then `layout_arms.py`, which re-checks parallelism,
train/held-out disjointness (rows, movies and loose text), empty lines and nesting, and refuses to write if
any check fails.

## Uses

Secondary scale comparison only, with English as the shared anchor. Never ranked against UN or Bible
languages (different content). Not for training deployed systems.

## Distribution

**Metrics only.** OPUS grants no license for this text ("We do not own any of the text from which the data has
been extracted"; the Hugging Face mirror says "unknown"). Therefore no text, no tokenizers and no weights are
published from these runs; the training workflow never exports `os-*` weights. Metrics (CC BY 4.0) carry line
ids, not text. Every publication using these results links http://www.opensubtitles.org/ and cites Lison &
Tiedemann (2016).

## Maintenance

Maintained by the study author. S_max and the held-out sizes are registered in the pre-registration (§3);
changes go to `prereg/DEVIATIONS.md`.
