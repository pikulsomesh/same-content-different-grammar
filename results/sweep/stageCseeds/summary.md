# Sweep stageCseeds: 12 finished runs

Dev split: Mark (training books only). Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).

| run | tokenizer | point | params | epochs | pooled_log2_ratio | cmn_final | eng_final | tur_final | cmn_best_epoch | eng_best_epoch | tur_best_epoch | minutes_mean | winner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dropout0.3_size4x128_epochs40_lr0.002-75e238 | bpe | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002} | 1448704 | 40 | 0.003 | 124.993 | 149.722 | 149.808 | 40.0 | 40.0 | 40.0 | 19.3 | True |
| dropout0.2_size4x128_epochs40_lr0.002-ef0886 | bpe | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002} | 1448704 | 40 | 0.01619 | 124.705 | 151.893 | 152.124 | 38.0 | 32.0 | 36.0 | 22.0 | False |
