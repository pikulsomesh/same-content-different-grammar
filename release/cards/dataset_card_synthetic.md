---
license: $license
pretty_name: Same Content, Different Grammar — synthetic content-identical corpus
language:
$language_list
tags:
- parallel-corpus
- synthetic
- content-identical
- linguistic-typology
task_categories:
- text-generation
---

<!-- Phase 2 only: used if the pre-registered decision gate calls for a synthetic corpus (brief §8).
     Fill from the generation run log; every $field must be set before upload. -->

# Same Content, Different Grammar: synthetic content-identical corpus

Document N carries the same content in every language. It was written by one open-weight model
($generator_model, $generator_license) from shared, language-neutral content specifications, so that
languages differ in grammar and script but not in what the text says.

## Splits (per language)

| Split | Size | Purpose |
| --- | --- | --- |
| `pretrain` | $pretrain_words words | Language-model training (stories, explanations, dialogue) |
| `tasks` | 1,000 items × 5 tasks | Within-language task fine-tuning |
| `test` | 5,000 documents + 1,000 items per task | Identical items in every language |

## How it was made

- **Content specifications:** `specs/` (released here), built from the WOLD (World Loanword Database) concept list via Concepticon.
- **Generator:** $generator_model at revision $generator_revision; decoding settings in `generation_config.json`; prompts in `prompts/`.
- **Provider per language:** `provider_log.csv` (self-hosted, NVIDIA, or Amazon Bedrock), so any provider effect can be checked.
- **Quality checks:** translationese and naturalness checks (brief §8e); results in `quality/`.
- **No Claude output** is in this corpus. Claude was used only to judge quality, never to write text.

## License

$license, compatible with the generator's license. Check the generator provider's terms before assuming
outputs are free of extra conditions: providers whose terms forbid distributing generated content were not
used for this corpus.
