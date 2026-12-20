# Sweep stage1: 26 finished runs

Dev split: Mark (training books only). Score: final dev bits per verse; pooled = mean over languages of log2(score / best in language).

| run | tokenizer | point | params | epochs | pooled_log2_ratio | cmn_final | eng_final | tur_final | cmn_best_epoch | eng_best_epoch | tur_best_epoch | minutes_mean | winner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| dropout0.0_size4x128_lr0.002-54d6d0 | bpe | {"model.dropout": 0.0, "model.size": "4x128", "train.lr": 0.002} | 1448704 | 10 | 0.0 | 142.663 | 149.917 | 161.127 | 10.0 | 8.0 | 9.0 | 5.8 | True |
| dropout0.0_size4x192_lr0.001-545f7e | bpe | {"model.dropout": 0.0, "model.size": "4x192", "train.lr": 0.001} | 2762880 | 10 | 0.02106 | 145.273 | 152.078 | 162.966 | 9.0 | 8.0 | 9.0 | 11.9 | False |
| dropout0.1_size4x192_lr0.001-9067e9 | bpe | {"model.dropout": 0.1, "model.size": "4x192", "train.lr": 0.001} | 2762880 | 10 | 0.02257 | 146.684 | 150.887 | 163.184 | 10.0 | 10.0 | 10.0 | 10.8 | False |
| dropout0.2_size4x192_lr0.001-7a70bd | bpe | {"model.dropout": 0.2, "model.size": "4x192", "train.lr": 0.001} | 2762880 | 10 | 0.04465 | 148.557 | 153.088 | 166.27 | 10.0 | 10.0 | 10.0 | 7.8 | False |
| dropout0.0_size4x128_lr0.001-f1d2a5 | bpe | {"model.dropout": 0.0, "model.size": "4x128", "train.lr": 0.001} | 1448704 | 10 | 0.05548 | 148.605 | 155.649 | 167.208 | 10.0 | 10.0 | 10.0 | 5.2 | False |
| dropout0.1_size4x128_lr0.001-809d65 | bpe | {"model.dropout": 0.1, "model.size": "4x128", "train.lr": 0.001} | 1448704 | 10 | 0.06917 | 150.362 | 156.268 | 169.35 | 10.0 | 10.0 | 10.0 | 4.9 | False |
| dropout0.2_size4x128_lr0.001-dce19b | bpe | {"model.dropout": 0.2, "model.size": "4x128", "train.lr": 0.001} | 1448704 | 10 | 0.09282 | 152.362 | 158.898 | 172.645 | 10.0 | 10.0 | 10.0 | 5.3 | False |
| dropout0.1_size4x128_lr0.002-a986cf | bpe | {"model.dropout": 0.1, "model.size": "4x128", "train.lr": 0.002} | 1448704 | 10 | None | 145.222 | None | None | 10.0 | None | None | 5.6 | False |
| dropout0.2_size4x128_lr0.002-2a45a8 | bpe | {"model.dropout": 0.2, "model.size": "4x128", "train.lr": 0.002} | 1448704 | 10 | None | None | 152.874 | 163.65 | None | 10.0 | 10.0 | 4.1 | False |
| dropout0.0_size4x192_lr0.002-db85e7 | bpe | {"model.dropout": 0.0, "model.size": "4x192", "train.lr": 0.002} | 2762880 | 10 | None | None | 150.444 | 163.786 | None | 8.0 | 8.0 | 7.2 | False |
