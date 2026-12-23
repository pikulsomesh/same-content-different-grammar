# Training an arm on Colab

One Colab GPU runtime (T4, L4 or A100) trains a whole arm with `scripts/colab/train_arm.py`. Keep every run of
an arm on the same hardware and precision; never mix Colab and GitHub runners within an arm.

```python
from google.colab import drive; drive.mount('/content/drive')
!git clone https://github.com/pikulsomesh/same-content-different-grammar.git /content/repo
%cd /content/repo
!pip -q install -e . "tokenizers<1.0" safetensors
import os; os.environ["GH_TOKEN"] = "<token with contents:write>"   # for data download and --push
# 1. benchmark (200 steps, dev split): prints minutes; pick --concurrent from GPU memory
!python scripts/colab/train_arm.py --arm synth --langs eng --tokenizers byte --seeds 0 \
    --config configs/bible.yaml --data-root data/processed/synth \
    --data-build "bash scripts/launch/build_synth.sh" --bench 200
# 2. the arm (re-run the same cell after a disconnect; runs resume from Drive)
!python scripts/colab/train_arm.py --arm synth --langs @data/bible/selection.csv:lang --tokenizers byte \
    --seeds 0,1,2 --config configs/bible.yaml --data-root data/processed/synth \
    --data-build "bash scripts/launch/build_synth.sh" --concurrent 4 --push
```

Finished runs are pushed to branch `results/colab-<arm>`; a Claude thread opens and merges the PR.
