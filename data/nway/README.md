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

## Pipeline (run on the Mac Mini; OPUS is not reachable from the cloud build container)

```bash
# 1. English-paired Moses bitexts from OPUS (several GB in total)
data/nway/download_opus_moses.sh OpenSubtitles v2018 fa tr hu fi ar ru zh_cn fr es

# 2. Measure the multi-way overlap first: total rows / English MB, and what dropping each language would add
python data/nway/build_pivot_nway.py --pairs data/raw/opus/OpenSubtitles/v2018 \
    --langs fa tr hu fi ar ru zh_cn fr es --measure

# 3. Build the aligned files (data/raw/nway/os.<lang>, os.ids)
python data/nway/build_pivot_nway.py --pairs data/raw/opus/OpenSubtitles/v2018 \
    --langs fa tr hu fi ar ru zh_cn fr es --out data/raw/nway --name os

# 4. Cut slices with the same slicer as the UN arm (choose --sizes from step 2)
python data/un/prepare_un_slices.py --src data/raw/nway --prefix os \
    --langs en fa tr hu fi ar ru zh_cn fr es --out data/processed/opensubs \
    --sizes 5MB 50MB 100MB \
    --source-name "OpenSubtitles v2018 via OPUS (Lison & Tiedemann, LREC 2016)" \
    --acknowledgement "http://www.opensubtitles.org/"
```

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
