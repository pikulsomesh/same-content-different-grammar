# Data

Scripts that download and prepare corpora, plus small committed metadata.

- `languages.csv` – the 50-language sample (ISO 639-3 code, family, script, chosen eBible translation, license).
- eBible: https://github.com/BibleNLP/ebible – verse-aligned; each translation keeps its own license. Check before redistributing derived data.
- UN Parallel Corpus v1.0 (Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016): acknowledge the United Nations as the source.
  Download and slicing scripts are in `un/` (see `un/README.md`); output goes to `data/processed/un/<lang>/train_{5,50,500}MB.txt`, `valid.txt`, `test.txt`.
- OpenSubtitles via OPUS (Lison & Tiedemann, LREC 2016): extra scale-arm languages (Turkish, Persian, Hungarian, Finnish), built as an English-pivot N-way corpus. See `nway/README.md`. No redistribution.

Processed Bible data expected by the trainer (one directory per language, written by the data pipeline):

```
data/processed/bible/<lang>/train.txt   # one verse per line, verses in canonical order
data/processed/bible/<lang>/test.txt    # held-out books; line i is the same verse in every language
data/processed/bible/<lang>/test_ids.txt
data/processed/bible/<lang>/dev.txt     # pilot split: whole books taken from the training side
data/processed/bible/<lang>/dev_ids.txt
```

The trainer scores `test.txt` unless given `--eval-split dev`. The pre-registration forbids scoring
the held-out books before it is frozen, so hyperparameter pilots and debugging runs must pass
`--eval-split dev`, with `dev` books removed from `train.txt` for those runs. A verse missing in any
translation must be dropped from every language: the trainer refuses empty held-out lines.
Held-out verses longer than the context are scored in full with a sliding window.

`data/raw/` and `data/processed/` are git-ignored.
