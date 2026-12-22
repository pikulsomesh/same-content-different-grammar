# Open release

How models, metrics and the review mirror are produced. Nothing here uploads unless asked explicitly.

| File | What it is |
| --- | --- |
| `LICENSES.md` | License and attribution notes for every data source, and the weights rule |
| `CHECKLIST.md` | Licensing checklist (brief §15) with status and evidence |
| `ANONYMOUS_MIRROR.md` | Plan for the NeurIPS anonymous mirror |
| `bible_licenses.csv` | Per-language Bible license audit and release tier (`weights+metrics`, `metrics-only`, `weights-pending`) |
| `license_overrides.csv` | License findings that replace the selection file's entry, with evidence |
| `anon_terms.txt` | Identity strings replaced in the anonymous mirror |
| `cards/` | Model card and dataset card templates; model cards are filled from each run's `meta.json` and `curve.jsonl` |
| `../data/bible/split_manifest.json` | SHA-256 of every Bible split file in the registered build |
| `datasheets/` | One datasheet per training corpus (Bible, second translations, UN, OpenSubtitles, counterfactual variants) |

## Commands

```bash
pip install -e ".[release]"

# 1. License audit (after data/bible/selection.csv changes)
python scripts/release/audit_licenses.py

# 1b. Preview the model cards from run records (writes build/cards/, no network)
python scripts/release/render_cards.py --runs results --out build/cards

# 2. Stage the Hugging Face upload and print the plan (dry run, no token needed)
python scripts/release/hf_push.py --runs results --weights checkpoints --namespace <hf-namespace>

# 3. Upload (only with Somesh's go-ahead): private repositories first
HF_TOKEN=... python scripts/release/hf_push.py --runs results --weights checkpoints \
    --namespace <hf-namespace> --upload --confirm <hf-namespace>
#    ...check them on the Hub, then re-run with --public to create public repositories

# 4. Anonymous mirror for review
python scripts/release/anonymize.py --out /tmp/scdg-anon
```

Weights from GitHub-runner training arrive as `weights-<arm>-<lang>-<tok>-seed<k>` artifacts (license-gated
in `.github/workflows/train-matrix.yml`). **GitHub deletes them after 90 days.** Fetch them with
`python scripts/release/fetch_weights.py --download` (without the flag it only reports coverage), which unpacks
into `checkpoints/<arm>/<lang>/<tok>/seed<k>/`; then pass `--weights checkpoints`. Each holds `model.safetensors` (weights only), `tokenizer.json` and `framework.txt`,
written by `python -m scdg.release.export --workdir <run workdir> --out <dir>`.

Repository layout on the Hub: one model repository per arm × language (`scdg-bible-eng`, …) with one
subfolder per tokenizer and seed (`bpe-seed0/`, …), and one dataset `scdg-results` with every run's metrics.
