# Data

Scripts that download and prepare corpora, plus small committed metadata.

- `languages.csv` – the 50-language sample (ISO 639-3 code, family, script, chosen eBible translation, license).
- eBible: https://github.com/BibleNLP/ebible – verse-aligned; each translation keeps its own license. Check before redistributing derived data.
- UN Parallel Corpus v1.0 (Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016): acknowledge the United Nations as the source.
  Download and slicing scripts are in `un/` (see `un/README.md`); output goes to `data/processed/un/<lang>/train_{5,50,500}MB.txt`, `valid.txt`, `test.txt`.

Processed Bible data expected by the trainer (one directory per language, written by the data pipeline):

```
data/processed/bible/<lang>/train.txt   # one verse per line, verses in canonical order
data/processed/bible/<lang>/test.txt    # held-out books; line i is the same verse in every language
data/processed/bible/<lang>/test_ids.txt
```

`data/raw/` and `data/processed/` are git-ignored.
