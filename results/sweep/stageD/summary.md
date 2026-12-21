# Sweep stageD: 6 finished runs

Dev split: Mark (training books only). Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).

| run | tokenizer | point | params | epochs | pooled_log2_ratio | cmn_final | eng_final | tur_final | cmn_best_epoch | eng_best_epoch | tur_best_epoch | minutes_mean | winner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dropout0.2_size4x128_epochs40_lr0.002_weight_decay0.3-a8b12b | bpe | {"model.dropout": 0.2, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002, "train.weight_decay": 0.3} | 1448704 | 40 | 0.00319 | 122.236 | 148.462 | 148.843 | 40.0 | 38.0 | 38.0 | 12.0 | True |
| dropout0.3_size4x128_epochs40_lr0.002_weight_decay0.3-a40423 | bpe | {"model.dropout": 0.3, "model.size": "4x128", "train.epochs": 40, "train.lr": 0.002, "train.weight_decay": 0.3} | 1448704 | 40 | 0.00522 | 123.57 | 148.27 | 148.05 | 40.0 | 38.0 | 38.0 | 12.4 | False |
