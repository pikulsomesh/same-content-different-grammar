# Sweep final-byte: 24 finished runs pooled from stageBbyte, stageCbyte

Dev split: Mark (training books only). Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).

| run | tokenizer | point | params | epochs | pooled_log2_ratio | cmn_final | eng_final | tur_final | cmn_best_epoch | eng_best_epoch | tur_best_epoch | minutes_mean | winner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dropout0.2_size4x128_epochs30_lr0.004-8c6ff4 | byte | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 30, "train.lr": 0.004} | 957312 | 30 | 0.0 | 161.809 | 169.241 | 167.021 | 30.0 | 30.0 | 30.0 | 45.5 | True |
| dropout0.2_size4x128_epochs30_lr0.002-7ea6d6 | byte | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 30, "train.lr": 0.002} | 957312 | 30 | 0.07672 | 164.864 | 187.398 | 173.652 | 30.0 | 30.0 | 30.0 | 45.2 | False |
| dropout0.2_size4x128_epochs20_lr0.004-80c2d2 | byte | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 20, "train.lr": 0.004} | 957312 | 20 | 0.08642 | 172.065 | 180.355 | 176.401 | 20.0 | 20.0 | 20.0 | 29.7 | False |
| dropout0.3_size4x128_epochs40_lr0.004-cc80f2 | byte | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.004} | 957312 | 40 | 0.0993 | 168.771 | 186.846 | 178.308 | 38.0 | 38.0 | 40.0 | 73.6 | False |
| dropout0.2_size4x128_epochs30_lr0.001-2582eb | byte | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 30, "train.lr": 0.001} | 957312 | 30 | 0.12686 | 170.408 | 195.049 | 179.148 | 30.0 | 30.0 | 30.0 | 34.8 | False |
| dropout0.3_size4x128_epochs40_lr0.002-75e238 | byte | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002} | 957312 | 40 | 0.13067 | 170.35 | 196.784 | 179.043 | 40.0 | 40.0 | 40.0 | 58.7 | False |
| dropout0.2_size4x128_epochs20_lr0.002-ebeee4 | byte | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 20, "train.lr": 0.002} | 957312 | 20 | 0.16917 | 176.773 | 199.62 | 184.262 | 19.0 | 20.0 | 19.0 | 28.0 | False |
| dropout0.2_size4x128_epochs20_lr0.001-6a7abb | byte | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 20, "train.lr": 0.001} | 957312 | 20 | 0.24035 | 184.674 | 210.837 | 193.637 | 20.0 | 20.0 | 20.0 | 33.4 | False |
