"""Read a results tree and the language table into tidy pandas tables."""

from __future__ import annotations

import csv
import json
import math
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .schema import RunKey, SchemaError, check_bits, split_lang, validate_jsonl_record

RUN_COLS = ["arm", "lang", "tokenizer", "seed"]
CF_ARMS_SUFFIX = "-cf"

# Columns the language table must have, and optional ones the analysis uses when present.
LANG_REQUIRED = ["lang", "family", "word_order", "morphology", "script_type"]
LANG_OPTIONAL = [
    "name", "script", "byte_premium", "translation_style", "adposition_order", "relclause_order",
    "gender", "case_count", "pro_drop", "politeness_pronouns", "evidentiality", "quality_risk",
]


@dataclass
class Run:
    key: RunKey
    frac: np.ndarray          # (C,) fraction of training at each evaluation, ascending
    step: np.ndarray          # (C,)
    total_bits: np.ndarray    # (C,) bits over the whole held-out set
    item_ids: list[str]       # (V,)
    final_bits: np.ndarray    # (V,) bits per item at the final checkpoint
    item_tokens: np.ndarray   # (V,) or NaN
    item_curve: np.ndarray | None  # (C, V) bits per item at every checkpoint, when logged
    n_params: float = np.nan
    train_tokens: float = np.nan
    dev_bits: np.ndarray | None = None  # (C,) dev-book bits at each checkpoint, when the trainer logs them
    unusable: str | None = None  # why the run has no usable results (unfinished, non-finite loss): a failed run


def _unusable(key: RunKey, reason: str) -> Run:
    e = np.array([], dtype=float)
    return Run(key=key, frac=e, step=e, total_bits=e, item_ids=[], final_bits=e, item_tokens=e, item_curve=None,
               unusable=reason)


def _finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _read_jsonl_run(path: Path, key: RunKey) -> Run:
    recs = []
    with path.open() as fh:
        for i, line in enumerate(fh, 1):
            if line.strip():
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError as e:
                    raise SchemaError(f"{path}:{i}: invalid JSON ({e})") from e
                validate_jsonl_record(rec, key, f"{path}:{i}")
                recs.append(rec)
    if not recs:
        raise SchemaError(f"{path}: no records")
    recs.sort(key=lambda r: r["frac"])
    if len({r["frac"] for r in recs}) != len(recs):
        raise SchemaError(f"{path}: duplicate checkpoints (same frac)")
    n = len(recs[-1]["item_bits"])
    if any(len(r["item_bits"]) != n for r in recs):
        raise SchemaError(f"{path}: item count changes between checkpoints")
    curve = np.array([r["item_bits"] for r in recs], dtype=float)
    last = recs[-1]
    return Run(
        key=key,
        frac=np.array([r["frac"] for r in recs], dtype=float),
        step=np.array([r["step"] for r in recs]),
        total_bits=curve.sum(axis=1),
        item_ids=[str(x) for x in last.get("item_ids", range(n))],
        final_bits=curve[-1],
        item_tokens=np.asarray(last["item_tokens"], float) if "item_tokens" in last else np.full(n, np.nan),
        item_curve=curve,
        n_params=float(last.get("n_params", np.nan)),
        train_tokens=float(last.get("tokens_seen", np.nan)),
    )


def _check_eval_split(meta_p: Path, arm: str) -> None:
    """Confirmatory analysis reads test-split runs only: pilots score a dev split (``--eval-split dev``).

    A run that scored another split must sit in an arm named for that split (``<arm>-<split>``, e.g. the
    ``bible-ngram-dev`` arm scripts/ngram_baseline.py writes), which no gate or registered model reads.
    """
    if not meta_p.exists():
        return
    split = json.loads(meta_p.read_text()).get("eval_split")
    if split is not None and split != "test" and not arm.endswith(f"-{split}"):
        raise SchemaError(f"{meta_p}: eval_split={split!r}, not 'test', in arm {arm!r}; a run that scored another split "
                          "(e.g. a pilot on dev books) cannot enter the confirmatory analysis. Move it out of the results "
                          f"tree or into an arm named '<arm>-{split}'.")


def _read_dir_run(path: Path, key: RunKey) -> Run:
    meta_p, curve_p, verse_p = path / "meta.json", path / "curve.jsonl", path / "verse_bits.tsv"
    # A run stopped by a non-finite loss (scdg.train raises) or not finished has no final evaluation and no
    # verse_bits.tsv. It is loaded as a failed run (prereg section 8), not allowed to abort the whole build.
    missing = [p.name for p in (meta_p, curve_p, verse_p) if not p.exists()]
    if missing:
        return _unusable(key, f"incomplete: no {', '.join(missing)} (unfinished, or stopped by a non-finite loss)")
    meta = json.loads(meta_p.read_text())
    total = meta.get("total_steps")
    if not total:
        raise SchemaError(f"{meta_p}: total_steps missing")
    recs = [json.loads(l) for l in curve_p.read_text().splitlines() if l.strip()]
    recs.sort(key=lambda r: r["step"])
    if not recs or recs[-1]["step"] != total:
        return _unusable(key, f"incomplete: last evaluation is not at total_steps={total}")
    for r in recs:
        if not _finite(r.get("test_bits_total")) or (r.get("train_loss") is not None and not _finite(r["train_loss"])):
            return _unusable(key, f"non-finite loss or test bits at step {r['step']}")
    with verse_p.open() as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    ids = [r["verse_id"] for r in rows]
    final = np.array([float(r["bits"]) for r in rows])
    if not np.isfinite(final).all():
        return _unusable(key, f"non-finite final bits in {verse_p.name}")
    tokens = np.array([float(r["tokens"]) for r in rows]) if rows and "tokens" in rows[0] else np.full(len(rows), np.nan)
    curve = None
    if all("verse_bits" in r for r in recs):
        for r in recs:
            check_bits(r["verse_bits"], f"{curve_p}: step {r['step']}")
        curve = np.array([r["verse_bits"] for r in recs], dtype=float)
        if curve.shape[1] != len(ids):
            raise SchemaError(f"{curve_p}: verse_bits length {curve.shape[1]} != {len(ids)} verses in {verse_p.name}")
    return Run(
        key=key,
        frac=np.array([r["step"] / total for r in recs], dtype=float),
        step=np.array([r["step"] for r in recs]),
        total_bits=np.array([r["test_bits_total"] for r in recs], dtype=float),
        item_ids=ids,
        final_bits=final,
        item_tokens=tokens,
        item_curve=curve,
        n_params=float(meta.get("params", np.nan)),
        train_tokens=float(meta.get("train_tokens", np.nan)),
        dev_bits=_dev_bits(recs),
    )


def _dev_bits(recs: list[dict]) -> np.ndarray | None:
    """Dev-book bits per checkpoint, or None unless every checkpoint has a finite value.

    The trainer writes ``dev_bits_total: null`` when no dev split was scored; a missing or non-finite value at any
    checkpoint would make the dev-best checkpoint arbitrary (np.argmin returns the first NaN), so the dev-best
    secondary is then left undefined (NaN) rather than silently using the 5% checkpoint.
    """
    vals = [r.get("dev_bits_total") for r in recs]
    if not vals or not all(_finite(v) for v in vals):
        return None
    return np.array(vals, dtype=float)


def read_run(path: Path, root: Path, require_test_split: bool = False) -> Run:
    key = RunKey.from_path(path, root)
    if require_test_split and path.is_dir():
        _check_eval_split(path / "meta.json", key.arm)
    return _read_dir_run(path, key) if path.is_dir() else _read_jsonl_run(path, key)


def find_runs(root: Path) -> list[Path]:
    runs = [p for p in root.glob("*/*/*/seed*") if p.is_dir() or p.suffix == ".jsonl"]
    return sorted(p for p in runs if not p.name.startswith("."))


def normalized_auc(frac: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Learning-curve area divided by the final value (prereg section 4).

    Trapezoid rule over the checkpoints after the untrained one (frac > 0), divided by the
    value at the last checkpoint. ``y`` may be (C,) or (C, V); the result is () or (V,).
    It isolates curve *shape*: two runs with equal endpoints differ only if one learned faster.
    """
    keep = frac > 0
    x, yy = frac[keep], y[keep]
    if len(x) < 2:
        return np.full(y.shape[1:], np.nan) if y.ndim > 1 else np.nan
    fn = getattr(np, "trapezoid", None) or np.trapz
    return fn(yy, x, axis=0) / yy[-1]


def first_checkpoint_failure(frac: np.ndarray, total_bits: np.ndarray) -> bool:
    """Prereg section 8: final test surprisal above the run's own *first checkpoint*.

    The first checkpoint is the first evaluation after training starts (frac > 0, i.e. 5% of training), not the
    untrained model at step 0, which nearly every run beats.
    """
    trained = np.flatnonzero(frac > 0)
    return bool(len(trained) > 1 and total_bits[-1] > total_bits[trained[0]])


@dataclass
class Results:
    """Tidy views of a results tree.

    curves: one row per run and checkpoint (whole held-out set).
    runs:   one row per run used by the analysis (final surprisal, learning-curve area, size covariates);
            failed runs, unneeded reruns and failed languages are only in ``all_runs``.
    items:  one row per run and held-out item at the final checkpoint (log2 bits; per-item
            normalized area when per-checkpoint verse bits were logged).
    """

    curves: pd.DataFrame
    runs: pd.DataFrame
    items: pd.DataFrame
    all_runs: pd.DataFrame | None = None  # every run found, with its prereg section 8 status

    @property
    def arms(self) -> list[str]:
        return sorted(self.runs["arm"].unique())

    def natural(self) -> pd.DataFrame:
        """Runs on unmodified text (no counterfactual variant, no extra translation)."""
        return self.runs[self.runs["variant"].isna()]

    def counterfactual(self, arm: str = "bible") -> pd.DataFrame:
        """Counterfactual runs of ``arm`` (stored in ``arm`` or ``arm-cf``)."""
        r = self.runs
        return r[r["variant"].notna() & r["arm"].isin([arm, arm + CF_ARMS_SUFFIX])]


def load_results(root: str | Path, require_test_split: bool = True) -> Results:
    """Load every run under ``root`` and apply the registered rerun rule (prereg section 8).

    ``require_test_split`` (default, for the confirmatory analysis): a run directory whose meta.json records an
    ``eval_split`` other than ``test`` raises SchemaError, unless its arm is named for that split (``<arm>-dev``).

    ``Results.runs`` / ``items`` / ``curves`` hold the runs the analysis uses; ``Results.all_runs`` holds every run
    found, with its ``status`` (see :func:`apply_rerun_rule`).
    """
    root = Path(root)
    paths = find_runs(root)
    if not paths:
        raise FileNotFoundError(f"no runs under {root}/<arm>/<lang>/<tokenizer>/seed<k>[.jsonl]")
    curves, runs, items = [], [], []
    for p in paths:
        r = read_run(p, root, require_test_split)
        k = dict(zip(RUN_COLS, (r.key.arm, r.key.lang, r.key.tokenizer, r.key.seed)))
        base, variant = split_lang(r.key.lang)
        if r.unusable is not None:
            runs.append(dict(**k, base=base, variant=variant, n_items=0, n_checkpoints=0, final_bits=np.nan,
                             final_bits_per_item=np.nan, mean_log2_bits=np.nan, auc_norm=np.nan, tokens_per_item=np.nan,
                             n_params=np.nan, train_tokens=np.nan, has_item_curves=False, failed=True,
                             fail_reason=r.unusable))
            continue
        n = len(r.item_ids)
        mean_bits = r.total_bits / n
        curves.append(pd.DataFrame({**k, "step": r.step, "frac": r.frac, "total_bits": r.total_bits,
                                    "mean_item_bits": mean_bits}))
        log2b = np.log2(np.clip(r.final_bits, 1e-12, None))
        failed = first_checkpoint_failure(r.frac, r.total_bits)
        runs.append(dict(
            **k, base=base, variant=variant, n_items=n, n_checkpoints=int((r.frac > 0).sum()),
            final_bits=float(r.total_bits[-1]), final_bits_per_item=float(mean_bits[-1]),
            mean_log2_bits=float(log2b.mean()), auc_norm=float(normalized_auc(r.frac, mean_bits)),
            tokens_per_item=float(np.nanmean(r.item_tokens)) if np.isfinite(r.item_tokens).any() else np.nan,
            n_params=r.n_params, train_tokens=r.train_tokens, has_item_curves=r.item_curve is not None,
            failed=failed, fail_reason="final test surprisal above the first checkpoint" if failed else None,
        ))
        it = pd.DataFrame({**k, "base": base, "variant": variant, "item": r.item_ids, "bits": r.final_bits, "log2_bits": log2b,
                           "tokens": r.item_tokens})
        it["auc_norm"] = normalized_auc(r.frac, r.item_curve) if r.item_curve is not None else np.nan
        # Dev-best checkpoint (prereg PR 30 secondary): test bits at the checkpoint with the lowest dev-book bits,
        # among trained checkpoints, when the trainer logs dev bits beside the test bits.
        if r.dev_bits is not None and r.item_curve is not None and (r.frac > 0).any():
            trained = np.where(r.frac > 0)[0]
            best = trained[np.argmin(r.dev_bits[trained])]
            it["log2_bits_devbest"] = np.log2(np.clip(r.item_curve[best], 1e-12, None))
            runs[-1]["devbest_frac"] = float(r.frac[best])
        else:
            it["log2_bits_devbest"] = np.nan
        items.append(it)
    all_runs = apply_rerun_rule(pd.DataFrame(runs))
    used = all_runs.loc[all_runs["included"], RUN_COLS]

    def keep(df: pd.DataFrame) -> pd.DataFrame:
        return df.merge(used, on=RUN_COLS, how="inner") if len(df) else df

    res = Results(
        curves=keep(pd.concat(curves, ignore_index=True) if curves else pd.DataFrame(columns=[*RUN_COLS, "step", "frac"])),
        runs=all_runs[all_runs["included"]].reset_index(drop=True),
        items=keep(pd.concat(items, ignore_index=True) if items else pd.DataFrame(columns=[*RUN_COLS, "item"])),
        all_runs=all_runs,
    )
    _check(res)
    return res


def registered_seeds(arm: str, variant) -> int:
    """Seeds registered per (arm, language, tokenizer) cell: 3, or 5 for the Bible counterfactual arm (H4, H2b).

    Seeds at or above this number are reruns (prereg section 8: rerun with the next unused seed, 3, 4, ...).
    """
    is_cf = variant is not None and not (isinstance(variant, float) and np.isnan(variant))
    return 5 if is_cf and arm in ("bible", "bible" + CF_ARMS_SUFFIX) else 3


def apply_rerun_rule(runs: pd.DataFrame) -> pd.DataFrame:
    """Prereg section 8: a failed run is rerun once with the next unused seed; if the rerun also fails, the
    language is reported as failed and kept in tables, not silently dropped.

    Within each (arm, lang, tokenizer) cell, each failed registered seed (in order) is replaced by the next rerun
    seed (in order). Adds columns ``included`` (used by gates and models), ``replaces_seed``, ``lang_failed`` and
    ``status``, and ``seed_slot``: the registered seed a run stands for (its own seed, or the failed seed a rerun
    replaces), which gates use to pair seeds across languages. Failed runs, reruns that are not needed and every run of a failed language are not included, so a
    cell never contributes more than its registered seeds.
    """
    runs = runs.copy()
    runs["failed"] = runs["failed"].astype(bool)
    runs["included"] = False
    runs["replaces_seed"] = pd.array([pd.NA] * len(runs), dtype="Int64")
    runs["lang_failed"] = False
    runs["status"] = ""
    runs["seed_slot"] = runs["seed"].astype(int)
    for (arm, _lang, _tok), g in runs.groupby(["arm", "lang", "tokenizer"], sort=False):
        n_reg = registered_seeds(arm, g["variant"].iloc[0])
        g = g.sort_values("seed")
        reg, extra = g[g["seed"] < n_reg], list(g[g["seed"] >= n_reg].index)
        cell_failed = False
        for i, r in reg.iterrows():
            if not r["failed"]:
                runs.loc[i, ["included", "status"]] = [True, "ok"]
                continue
            why = r["fail_reason"]
            if not extra:
                runs.loc[i, "status"] = f"failed ({why}); rerun with the next unused seed pending"
                continue
            j = extra.pop(0)
            rr = runs.loc[j]
            if rr["failed"]:
                cell_failed = True
                runs.loc[i, "status"] = f"failed ({why}); rerun seed {rr['seed']} also failed"
                runs.loc[j, "status"] = f"rerun of seed {r['seed']}, failed ({rr['fail_reason']})"
            else:
                runs.loc[i, "status"] = f"failed ({why}); replaced by rerun seed {rr['seed']}"
                runs.loc[j, ["included", "status"]] = [True, f"rerun replacing failed seed {r['seed']}"]
                runs.loc[j, "replaces_seed"] = int(r["seed"])
                runs.loc[j, "seed_slot"] = int(r["seed"])
        for j in extra:
            runs.loc[j, "status"] = ("failed (" + str(runs.loc[j, "fail_reason"]) + "); " if runs.loc[j, "failed"] else "") + \
                f"seed beyond the {n_reg} registered, no failed run to replace: not used"
        if cell_failed:
            runs.loc[g.index, "lang_failed"] = True
            runs.loc[g.index, "included"] = False
            runs.loc[g.index, "status"] = "language failed (prereg section 8): " + runs.loc[g.index, "status"]
    return runs


def _check(res: Results) -> None:
    for (arm, tok), g in res.runs.groupby(["arm", "tokenizer"]):
        if g["n_items"].nunique() > 1:
            warnings.warn(f"arm={arm} tokenizer={tok}: runs have different numbers of held-out items "
                          f"{sorted(g['n_items'].unique())}; verse-level models use the shared items", stacklevel=3)
    a = res.all_runs
    bad = a[a["status"] != "ok"]
    if len(bad):
        warnings.warn("prereg section 8 (failed runs are rerun once with the next unused seed): "
                      + "; ".join(f"{r.arm}/{r.lang}/{r.tokenizer}/seed{r.seed}: {r.status}" for r in bad.itertuples()),
                      stacklevel=3)


def load_languages(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"language table {path} not found. It needs columns {LANG_REQUIRED} (optional: {LANG_OPTIONAL}). "
            "For fake data use the languages.csv written next to the fake results."
        )
    df = pd.read_csv(path, dtype={"lang": str})
    missing = [c for c in LANG_REQUIRED if c not in df.columns]
    if missing:
        raise SchemaError(f"{path}: language table is missing columns {missing}")
    if df["lang"].duplicated().any():
        raise SchemaError(f"{path}: duplicate language codes {df.loc[df['lang'].duplicated(), 'lang'].tolist()}")
    return df
