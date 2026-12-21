# Sweep stageC: 9 finished runs

Dev split: Mark (training books only). Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).

| run | tokenizer | point | params | epochs | pooled_log2_ratio | cmn_final | eng_final | tur_final | cmn_best_epoch | eng_best_epoch | tur_best_epoch | minutes_mean | winner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dropout0.3_size4x128_epochs40_lr0.004-cc80f2 | bpe | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.004} | 1448704 | 40 | 0.0 | 123.46 | 148.369 | 149.34 | 40.0 | 40.0 | 38.0 | 28.0 | True |
| dropout0.4_size4x128_epochs40_lr0.004-4fcc56 | bpe | {"model.dropout": 0.4, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.004} | 1448704 | 40 | 0.04083 | 130.29 | 151.021 | 151.346 | 40.0 | 38.0 | 38.0 | 15.8 | False |
| dropout0.4_size4x128_epochs40_lr0.002-084acb | bpe | {"model.dropout": 0.4, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002} | 1448704 | 40 | 0.04786 | 129.556 | 152.514 | 152.931 | 38.0 | 38.0 | 38.0 | 24.7 | False |
