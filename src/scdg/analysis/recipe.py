"""Recipe checks on the configs that trained runs record in meta.json (prereg §3).

Every run of an arm must use one recipe: the same model, optimizer, schedule, batch, epochs and framework in every
language and seed (tokenizers are compared separately, since the context length follows the tokenizer). Scale arms
also have registered epoch budgets, and the Bible arms train without truncation.
"""
from __future__ import annotations

import json

# Settings that do not change what is computed (checkpoint cadence in wall-clock time, eval micro-batching), and
# model.vocab_size, which train.py derives from the trained tokenizer: the recipe fixes the BPE target
# (tokenizer.vocab_size), and a small corpus can saturate below it (Tok Pisin: 3,419 types of 4,096).
IGNORED = {("train", "checkpoint_minutes"), ("train", "eval_batch_size"), ("model", "vocab_size")}

# prereg §3 "UN arm" / "OpenSubtitles scale set": epochs per scale tier, fixed December 21, 2026.
SCALE_EPOCHS = {"un-5mb": 10, "un-50mb": 10, "un-500mb": 2, "os-5mb": 10, "os-smax": 10}
SCALE_PREFIXES = ("un-", "os-")


def is_scale_arm(arm: str) -> bool:
    return arm.startswith(SCALE_PREFIXES)


def _derived(config: dict, section: str, key: str) -> bool:
    """``model.vocab_size`` is what the tokenizer reached, not a setting: a small corpus runs out of BPE merges
    before the requested size (Tok Pisin stops at 3,419 of 4,096). The requested ``tokenizer.vocab_size`` is
    still compared."""
    return (section, key) == ("model", "vocab_size") and "vocab_size" in (config.get("tokenizer") or {})


def recipe_items(config: dict | None) -> dict[str, object]:
    """Flatten a recorded config to {"section.key": value}, without settings in :data:`IGNORED`.
    Returns {} for configs that carry no training recipe (dry-run fakes, n-gram baselines)."""
    if not isinstance(config, dict) or "train" not in config or "model" not in config:
        return {}
    flat: dict[str, object] = {}
    for section, val in config.items():
        if isinstance(val, dict):
            for k, v in val.items():
                if (section, k) not in IGNORED and not _derived(config, section, k):
                    flat[f"{section}.{k}"] = v
        else:
            flat[section] = val
    return flat


def recipe_key(config: dict | None) -> str:
    return json.dumps(recipe_items(config), sort_keys=True, default=str)


def check_run_meta(arm: str, meta: dict) -> list[str]:
    """Problems with one run's recorded recipe (empty when fine or when no recipe was recorded)."""
    items = recipe_items(meta.get("config"))
    if not items:
        return []
    problems = []
    epochs = items.get("train.epochs")
    if arm in SCALE_EPOCHS and epochs is not None and epochs != SCALE_EPOCHS[arm]:
        problems.append(f"{arm} trains {SCALE_EPOCHS[arm]} epochs (prereg §3), run used {epochs}")
    if not is_scale_arm(arm):
        # Bible arms: every verse in context, training fails otherwise (prereg §3 context row)
        trunc = {k: meta.get(k) for k in ("truncated_train", "truncated_test", "truncated_dev") if meta.get(k)}
        if trunc:
            problems.append(f"Bible-arm run truncated verses {trunc} (prereg §3: must be 0)")
    return problems


def differing(keys: dict[str, str]) -> list[str]:
    """Settings that differ among runs, given {run label: recipe_key}."""
    dicts = [json.loads(k) for k in keys.values()]
    names = sorted(set().union(*dicts))
    return [n for n in names if len({json.dumps(d.get(n), sort_keys=True) for d in dicts}) > 1]
