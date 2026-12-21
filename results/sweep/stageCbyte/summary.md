# Sweep stageCbyte: 6 finished runs

Dev split: Mark (training books only). Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).

| run | tokenizer | point | params | epochs | pooled_log2_ratio | cmn_final | eng_final | tur_final | cmn_best_epoch | eng_best_epoch | tur_best_epoch | minutes_mean | winner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dropout0.3_size4x128_epochs40_lr0.004-cc80f2 | byte | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.004} | 957312 | 40 | 0.0 | 168.771 | 186.846 | 178.308 | 38.0 | 38.0 | 40.0 | 73.6 | True |
| dropout0.3_size4x128_epochs40_lr0.002-75e238 | byte | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002} | 957312 | 40 | 0.03138 | 170.35 | 196.784 | 179.043 | 40.0 | 40.0 | 40.0 | 58.7 | False |
