# UN scale arm: content-aligned 5 MB / 50 MB / 500 MB slices

Data for the UN scale arm (brief §7b): six languages (Arabic, Chinese, English, French, Russian,
Spanish), the same sentences in every language, at three training sizes.

## Source, access and terms (checked 2026-12-20)

- **Corpus:** United Nations Parallel Corpus v1.0, six-way aligned subcorpus: 86,307 documents,
  11,365,709 lines, 334,953,817 English tokens. Page: https://www.un.org/dgacm/en/content/uncorpus
- **Download:** https://www.un.org/dgacm/en/content/uncorpus/download lists the six-way plain-text
  archive as four parts, `UNv1.0.6way.tar.gz.00` to `.03` (at most 1 GB each), joined with
  `cat UNv1.0.6way.tar.gz.* > UNv1.0.6way.tar.gz`. No registration is mentioned.
  The script's default URL (`https://conferences.unite.un.org/uncorpus/Home/DownloadFile?filename=…`)
  is the address the corpus has used since release; it could not be tested from the build
  container (network blocked). If it fails, copy the part links from the download page into
  `UN_6WAY_URL_TEMPLATE`, or fetch the four parts by hand into `data/raw/un/`.
- **Terms of use:** free to use; provided without warranty; **users must acknowledge the United
  Nations as the source**; the UN accepts no liability. Cite:
  Ziemski, M., Junczys-Dowmunt, M. & Pouliquen, B. (2016). *The United Nations Parallel Corpus
  v1.0.* LREC 2016, Portorož. https://aclanthology.org/L16-1561/
- The archive contains `UNv1.0.6way.{ar,en,es,fr,ru,zh}` (line *i* is the same sentence in all six)
  and `UNv1.0.6way.ids` (first field of line *i* = its source document).
- Lines are aligned to English source documents, so the other five sides are translations from
  English. Keep that in mind when interpreting English's rank ("translationese" in five languages, not six).

## Run it (Mac Mini)

```bash
data/un/download_un6way.sh                  # ~4 GB download, ~15 GB unpacked, into data/raw/un/
python data/un/prepare_un_slices.py --src data/raw/un
# trainer directories per arm (run again after the H1b variants exist; scripts/launch/build_un_cf.sh does)
python data/nway/layout_arms.py --slices data/processed/un --out data/processed/un \
    --arm un-5mb=train_5MB --arm un-50mb=train_50MB --arm un-500mb=train_500MB
```

On a GitHub-hosted runner, `data/un/build_un_hosted.sh [CF_RUN_ID]` does download, slicing and layout
in one go (raw files on `/mnt`), adding the H1b variants from a finished `un-counterfactual.yml` run
only if that run's English slices are byte-identical. `.github/workflows/un-data.yml` runs it once and
pre-fills the train-matrix caches for all three arms; dispatch training with
`data_root=data/processed/un/<arm>`, `data_build="bash data/un/build_un_hosted.sh[ <CF_RUN_ID>]"`
(exactly as in the un-data run) and `data_key_files="data/un/**,data/nway/layout_arms.py"`.

The layout step writes `data/processed/un/<un-5mb|un-50mb|un-500mb>/<lang>/{train,test,test_ids,dev,dev_ids}.txt`
with ISO 639-3 names (`arb cmn eng fra rus spa`) and the counterfactual variants (`eng-cf-identity`,
`eng-cf-sov`, `eng-cf-consistent_head_final`, `eng-cf-localshuffle`) under their own names, hard-linked,
with item ids `<document>#<row>` shared by every language and variant. It refuses to write if the
held-out sets are not parallel or any training line leaks held-out text. Train with `configs/scale.yaml` (un-500mb: `configs/scale-500mb.yaml`, the registered 2-epoch budget).

Output goes to `data/processed/un/` (git-ignored):

```
data/processed/un/<lang>/train_5MB.txt     # one sentence per line; nested 5MB ⊂ 50MB ⊂ 500MB
data/processed/un/<lang>/train_50MB.txt
data/processed/un/<lang>/train_500MB.txt
data/processed/un/<lang>/valid.txt         # ~1 MB English, whole held-out documents
data/processed/un/<lang>/test.txt          # ~2 MB English, whole held-out documents; same for every size
data/processed/un/ids/<split>.tsv          # source line number + document id of each output line
data/processed/un/manifest.json            # settings, filter counts, lines/bytes/chars/sha256 per language
```

Line *k* of a split is the same sentence in every language. `manifest.json` is small; commit it to
`results/` or `data/` after the real run so the slices can be checked byte for byte.

## Design decisions (open to review)

| Choice | Default | Why |
| --- | --- | --- |
| Size unit | English UTF-8 bytes, 1 MB = 10^6 | Content is identical, so one anchor fixes the content amount; per-language bytes differ and are recorded in the manifest (the byte premium covariate) |
| Row filters | drop a row if any side is empty or > 2,000 characters; drop repeated English lines (keep first) | Always drop the whole six-way row, so alignment is never broken. De-duplication removes UN boilerplate ("Agenda item 3") and stops test lines reappearing in training. A length-ratio filter exists (`--max-ratio`) but is off |
| Normalization | Unicode NFC, whitespace runs → one space | Same for every language; no lowercasing or tokenization |
| Held-out split | whole documents, drawn first: test ≈ 2 MB, valid ≈ 1 MB English | Same evaluation set for all three sizes (needed for gate G2) and no document in both train and test |
| Slice sampling | random document order (seed `20261220`); each slice is a prefix | Nested slices, so 5 MB → 500 MB differ only in amount. The last document of each slice is cut at a line boundary to land just under the target |
| Line order in files | original corpus order | Lets the script stream; the trainer shuffles |

Things to decide before the real run: whether to also evaluate on the official UN dev/test sets
(`UNv1.0.testsets.tar.gz`, 4,000 lines each from 2015 documents); whether 2 MB of test text is
enough; and whether de-duplication should key on all six sides rather than English only.

## Tests

`pytest tests/test_un_slices.py` builds a small synthetic six-way corpus and checks alignment,
slice sizes, nesting, held-out disjointness, filters and determinism.
