# Extra scale-arm languages: OpenSubtitles N-way corpus

The six UN languages include no verb-final and no agglutinative language, and six languages are
too few for gate G2's rank correlation to mean much. The pre-registration review (Dec 20, 2026)
agreed to add 4 to 6 languages. Somesh chose **OpenSubtitles** as the source: it has human
translations, verb-final languages, and all six UN languages, so every language in this set is
ranked on one shared body of content.

## Proposed language set

| Added language | OPUS code | Why | OpenSubtitles2018 sentences |
| --- | --- | --- | --- |
| Turkish | `tr` | verb-final (SOV), agglutinative | 173M |
| Persian | `fa` | verb-final (SOV) | 13M |
| Hungarian | `hu` | agglutinative | 104M |
| Finnish | `fi` | agglutinative | 52M |

Plus the UN languages, which act as a bridge to the UN arm: `en`, `fr` (107M), `es` (214M), `ar` (84M),
`ru` (45M), `zh_cn` (31M). Japanese (3.2M) and Korean (2.3M) are too small. Counts are from Table 1 of
Lison, Tiedemann & Kouylekov (LREC 2018), https://aclanthology.org/L18-1275/

## Pipeline

One command builds everything for the two registered arms, `os-5mb` and `os-smax` (S_max = 15 MB,
pre-registration §3). It needs network access to OPUS (`object.pouta.csc.fi`), which GitHub-hosted
runners and the Mac Mini have and the cloud build containers do not:

```bash
data/nway/build_opensubs.sh                 # Mac Mini or any machine with ~12 GB free
data/nway/build_opensubs_hosted.sh          # GitHub-hosted runner: raw files go to /mnt
```

Steps (each is skipped when its output exists, so a rerun resumes):

1. `download_opus_moses.sh OpenSubtitles v2018 fa tr hu fi ar ru zh_cn fr es`: English-paired Moses zips
   (read in place, not unpacked).
2. `build_pivot_nway.py --name os`: the 10-way English-pivot corpus `data/raw/nway/os.{en,fa,...,ids}`.
3. `data/un/prepare_un_slices.py --prefix os --sizes 5MB 15MB --test-size 1MB --valid-size 0.5MB`: the
   UN slicer, unchanged, including the held-out overlap filter from PR 15 (a training row is dropped if
   its text in *any* language matches a held-out line of that language after case folding and removing
   punctuation, so a translation shared by two English lines cannot leak test text into one language).
4. `layout_arms.py`: trainer directories `data/processed/opensubs/<arm>/<lang>/` with `train.txt`,
   `test.txt` + `test_ids.txt` (same movies and same line order in all 10 languages, identical for both
   arms), and `dev.txt` + `dev_ids.txt` (the slicer's valid split). Languages are renamed to the ISO 639-3
   codes the analysis uses (`data/nway/opensubs_langs.csv`). It re-checks parallelism, train/held-out
   disjointness (rows, movies and loose text), empty lines and nesting, and refuses to write if any fails.

Held-out sizes are 1 MB test and 0.5 MB dev of English (about 30,000 and 15,000 lines): subtitle lines
are short, so this is plenty of items, and it leaves room for the 15 MB slice inside the 19.7 MB overlap.

Training uses `configs/scale.yaml` (~10M parameters, Bible recipe otherwise). Hosted runners:

```
gh workflow run train-matrix.yml -f arm=os-5mb -f langs=@data/nway/opensubs_langs.csv:lang \
  -f tokenizers=bpe -f seeds=0,1,2 -f config=configs/scale.yaml \
  -f data_root=data/processed/opensubs/os-5mb \
  -f data_build="bash data/nway/build_opensubs_hosted.sh" \
  -f data_key_files="data/nway/**,data/un/prepare_un_slices.py"
```

`.github/workflows/opensubs-data.yml` runs the build alone, publishes only `manifest.json` and
`layout.json`, and pre-fills the cache that the dispatch above restores. Weights trained on these arms
are never exported (`scripts/launch/weights_allowed.py`): OPUS grants no license for the text.

Persian has the smallest pair, so it goes first in `--langs`: the measuring step holds one entry
per English sentence of the first pair in memory.

## How alignment works

Each OPUS pair aligns English to one language. A row of the N-way corpus is an English sentence
(after Unicode NFC normalization and whitespace collapsing) that occurs in every pair, together
with its translation from each pair. Line *i* of every file therefore carries the same content.
Document ids are the movie directory (`<year>/<id>`) of the English subtitle in the first pair, so
the slicer's held-out test and valid sets are whole movies.

## Known limits (say these in the paper)

- **Size:** OpenSubtitles lines are short (about 30–40 English bytes), and the intersection over 10 pairs is far smaller than any single pair. 500 MB of English is unlikely; step 2 gives the real figure. Gate G2 for this set should compare 5 MB with the largest size every language reaches, and the pre-registration should name that size before training.
- **One translation per English sentence:** a frequent line such as "Yes." keeps only the first translation in each pair, and context across lines is lost wherever rows drop out.
- **Pivot through English:** most subtitles are translated from English, or from the same original, so all non-English sides are translations, as in the UN arm.
- **Register:** conversational subtitles, not formal UN prose. The six shared languages allow a check on whether rankings agree across the two corpora.
- **Terms:** OPUS states no license for OpenSubtitles. Cite Lison & Tiedemann (LREC 2016), link to http://www.opensubtitles.org/, and do not redistribute the text or derived slices.
