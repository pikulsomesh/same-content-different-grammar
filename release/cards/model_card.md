---
license: $license
language:
- $language_iso
library_name: pytorch
pipeline_tag: text-generation
tags:
- gpt2
- small-language-model
- linguistic-typology
- cross-lingual
- same-content-different-grammar
---

# $repo_name

Small monolingual GPT-2 (Generative Pre-trained Transformer 2) language models trained from scratch on
**$language_name** (`$lang`) for the study *Same Content, Different Grammar: Which Human Languages Do Small
Language Models Learn Fastest?* Every language in the study is trained with an identical architecture,
recipe and evaluation on text with the same content, so differences between languages reflect grammar and
writing system rather than what the text says.

Code, configuration and the pre-registration: $github_url

## Checkpoints in this repository

One subfolder per tokenizer and seed. BPE (byte-pair encoding) models use a 4,096-token vocabulary trained on
this language's training split only; byte models read raw UTF-8 bytes.

| Folder | Tokenizer | Seed | Parameters | Vocabulary | Training tokens |
| --- | --- | --- | --- | --- | --- |
$runs_table

Each folder holds `model.safetensors` (weights only), `config.json`, `tokenizer.json`,
`meta.json` (full run record, including the frozen recipe and git commit), `curve.jsonl` (learning curve:
held-out bits at every evaluation step) and `verse_bits.tsv` (bits for every held-out verse).

## How to load

```python
# pip install "scdg[release] @ git+$github_url"
from huggingface_hub import snapshot_download
from scdg.release.export import load_released
from scdg.tokenizers import load_tokenizer

path = snapshot_download("<namespace>/$repo_name", allow_patterns=["bpe-seed0/*"])
model = load_released(f"{path}/bpe-seed0")          # a PyTorch module
tok = load_tokenizer(f"{path}/bpe-seed0/tokenizer.json")
```

## Training data

- **Arm:** `$arm`
- **Source:** $source
- **Attribution:** $attribution

The training text itself is not redistributed here; the repository above has scripts that rebuild it from the
original source at a pinned version.

## Primary metric

**Verse surprisal:** the total bits the model needs to encode each held-out verse. Because every language's
held-out verses carry the same content, this number compares across languages and tokenizers, unlike
per-token perplexity.

## Intended use and limitations

- Research on how grammar and script affect learning in small language models. These are 1–10 million
  parameter models trained on a few megabytes of text; they are **not** useful text generators.
- The training text is a single translated religious text (or the corpus named above). It carries that
  domain's vocabulary, register and translation style, and the translation style differs between languages.
- Do not use these models for any decision about people or for content moderation.

## License

Weights: `$license`. The license follows the training text: weights trained on CC BY-SA text are released
under CC BY-SA 4.0; weights trained on public-domain or CC BY text under CC BY 4.0. Models trained on text
with NoDerivatives or NonCommercial terms are not released (their metrics are, in the results dataset).
Code is MIT.

## Citation

```bibtex
@misc{scdg2027,
  title  = {Same Content, Different Grammar: Which Human Languages Do Small Language Models Learn Fastest?},
  author = {Mohapatra, Somesh},
  year   = {2027},
  note   = {arXiv preprint, identifier to be added}
}
```
