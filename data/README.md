# Data

Scripts that download and prepare corpora, plus small committed metadata.

- `languages.csv` – the 50-language sample (ISO 639-3 code, family, script, chosen eBible translation, license).
- eBible: https://github.com/BibleNLP/ebible – verse-aligned; each translation keeps its own license. Check before redistributing derived data.
- UN Parallel Corpus v1.0 (Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016): acknowledge the United Nations as the source.
  Download and slicing scripts are in `un/` (see `un/README.md`); output goes to `data/processed/un/<lang>/train_{5,50,500}MB.txt`, `valid.txt`, `test.txt`.
- OpenSubtitles via OPUS (Lison & Tiedemann, LREC 2016): extra scale-arm languages (Turkish, Persian, Hungarian, Finnish), built as an English-pivot N-way corpus. See `nway/README.md`. No redistribution.

Bible arm: `python data/bible/prepare_bible.py all` builds the processed data expected by the
trainer (see `bible/README.md`; the translation for each language is in `bible/selection.csv`):

```
data/processed/bible/<lang>/train.txt   # one alignment unit (verse or merged verses) per line, canonical order
data/processed/bible/<lang>/dev.txt     # dev books (RQ4 selection only)
data/processed/bible/<lang>/test.txt    # held-out books; line i is the same unit in every language
data/processed/bible/<lang>/{train,dev,test}_ids.txt
```

`data/raw/` and `data/processed/` are git-ignored.
