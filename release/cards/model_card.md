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
**$language_name** (`$lang`) for the study *Same Content, Different Grammar: What Grammar Costs Small Language Models When Content Is Held Fixed* Within each arm of the study, every language is trained with the same
architecture, recipe and evaluation on parallel text (the same content), so that differences between languages
are not differences in what the text says. Translation style and writing system still differ.

Code and configuration: $github_url. The pre-registration is tagged
[`prereg-v1`]($github_url/tree/prereg-v1); later changes are dated in `prereg/DEVIATIONS.md`.

This card was generated from each run's `meta.json` and `curve.jsonl` by `scdg.release.cards`
(code version $code_version, commit `$git_sha`).

## Checkpoints in this repository

One subfolder per tokenizer and seed. BPE (byte-pair encoding) models use a vocabulary trained on this
language's training split only; byte models read raw UTF-8 bytes. Held-out bits are the total bits per
held-out $unit at the end of training (lower is better).

| Folder | Tokenizer | Seed | Parameters | Vocabulary | Training tokens | Held-out bits / $unit |
| --- | --- | --- | --- | --- | --- | --- |
$runs_table

Each folder holds `model.safetensors` (weights only), `config.json`, `tokenizer.json`,
`meta.json` (full run record, including the frozen recipe and git commit), `curve.jsonl` (learning curve:
held-out bits at every evaluation step) and `verse_bits.tsv` (bits for every held-out $unit).

## Architecture and recipe

$recipe_table

## How to load

```python
# pip install "scdg[release,torch] @ git+$github_url"
from huggingface_hub import snapshot_download
from scdg.release.export import load_released
from scdg.tokenizers import load_tokenizer

path = snapshot_download("<namespace>/$repo_name", allow_patterns=["$first_tag/*"])
model = load_released(f"{path}/$first_tag")          # a PyTorch module
tok = load_tokenizer(f"{path}/$first_tag/tokenizer.json")
```

## Training data

- **Arm:** `$arm` ($arm_description)
- **Source:** $source
- **Attribution:** $attribution
- **Datasheet:** $datasheet_url
$variant_note
The training text itself is not redistributed here; the repository above has scripts that rebuild it from the
original source at a pinned version.

## Primary metric

**Surprisal per held-out $unit:** the total bits the model needs to encode each held-out $unit. Because every
language's held-out ${unit}s carry the same content, this number compares across languages and tokenizers,
unlike per-token perplexity.

## Intended use and limitations

- Research on how grammar and script affect learning in small language models. These models have $model_size
  parameters and are trained on one narrow domain; they are **not** useful text generators.
- $domain_note
- Do not use these models for any decision about people or for content moderation.

## License

Weights: `$license`. The license follows the training text: weights trained on CC BY-SA text are released
under CC BY-SA 4.0; weights trained on public-domain, CC BY or attribution-only text under CC BY 4.0. Models
trained on text with NoDerivatives or NonCommercial terms, or with no license (OpenSubtitles), are not
released; their metrics are, in the results dataset. Code is MIT.

## Citation

```bibtex
@misc{mohapatra2026scdg,
  title  = {Same Content, Different Grammar: What Grammar Costs Small Language Models When Content Is Held Fixed},
  author = {Mohapatra, Somesh},
  year   = {2026},
  note   = {arXiv preprint, identifier to be added}
}
```
