"""Read a results tree and the language table into tidy pandas tables."""

from __future__ import annotations

import csv
import json
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import provenance
from . import recipe as recipe_mod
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
    nonfinite_loss: bool = False  # a logged training loss is NaN or inf (prereg section 8: a failed run)
    cf_lossless: dict | None = None  # counterfactual build flags copied by the trainer from cf_stats.json
    data_sha: str = ""  # recorded data hashes (meta data_sha256), canonical JSON; "" when not recorded
    recipe: str = "{}"  # recorded training config, canonical JSON (recipe.recipe_key); "{}" when not recorded


def _nonfinite(v) -> bool:
    """True for a logged number that is NaN or inf (None means 'not logged')."""
    if v is None:
        return False
    try:
        return not np.isfinite(float(v))
    except (TypeError, ValueError):
        return True


def _loss_nonfinite(meta: dict, recs: list[dict]) -> bool:
    keys = ("train_loss", "final_train_loss", "loss")
    return any(_nonfinite(meta.get(k)) for k in keys) or any(_nonfinite(r.get("train_loss")) for r in recs)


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
        nonfinite_loss=_loss_nonfinite({}, recs),
    )


def _check_provenance(meta: dict, meta_p: Path, key: RunKey, tag: str | None, repo: Path | None) -> None:
    """Refuse test-book results that the prereg does not allow (sections 3 and 8).

    A run trained under the untagged-test override (``SCDG_ALLOW_UNTAGGED_TEST``, unit tests and smoke runs) never
    counts. When the ``prereg-v1`` tag exists and the run records a commit id, that commit must descend from the
    tag (the rule scripts/interim.py applies). Trees without a recorded commit (fake and dry-run data) still load.
    """
    split = meta.get("eval_split")
    if split not in (None, "test"):
        return
    if meta.get("untagged_test_override"):
        raise SchemaError(f"{meta_p}: untagged_test_override is true: test books were scored before the "
                          f"{provenance.PREREG_TAG} tag existed (tests and smoke runs only, never a result)")
    sha = str(meta.get("git_sha") or "").strip().lower()
    if tag is None or repo is None or not provenance.SHA_RE.match(sha):
        return
    d = provenance.descends_from(repo, sha, tag)
    if d is None:
        raise SchemaError(f"{meta_p}: training commit {sha[:10]} not found in {repo}; cannot check that it "
                          f"descends from {provenance.PREREG_TAG}")
    if not d:
        raise SchemaError(f"{meta_p}: trained from {sha[:10]}, before the {provenance.PREREG_TAG} tag: "
                          "held-out test-book results count only after the tag")


def _read_dir_run(path: Path, key: RunKey, tag: str | None = None, repo: Path | None = None) -> Run:
    meta_p, curve_p, verse_p = path / "meta.json", path / "curve.jsonl", path / "verse_bits.tsv"
    for p in (meta_p, curve_p, verse_p):
        if not p.exists():
            raise SchemaError(f"{path}: missing {p.name} (run unfinished?)")
    meta = json.loads(meta_p.read_text())
    split = meta.get("eval_split")
    if split is not None and split != "test" and not key.arm.endswith(f"-{split}"):
        # a pilot scored on dev must never be read as a test result (arms named <arm>-dev are allowed)
        raise SchemaError(f"{meta_p}: eval_split={split!r}, not 'test', in arm {key.arm!r}")
    _check_provenance(meta, meta_p, key, tag, repo)
    problems = recipe_mod.check_run_meta(key.arm, meta)
    if problems:
        raise SchemaError(f"{meta_p}: " + "; ".join(problems))
    total = meta.get("total_steps")
    if not total:
        raise SchemaError(f"{meta_p}: total_steps missing")
    recs = [json.loads(l) for l in curve_p.read_text().splitlines() if l.strip()]
    recs.sort(key=lambda r: r["step"])
    if not recs or recs[-1]["step"] != total:
        raise SchemaError(f"{curve_p}: last evaluation is not at total_steps={total} (run unfinished?)")
    with verse_p.open() as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    ids = [r["verse_id"] for r in rows]
    final = np.array([float(r["bits"]) for r in rows])
    tokens = np.array([float(r["tokens"]) for r in rows]) if rows and "tokens" in rows[0] else np.full(len(rows), np.nan)
    curve = None
    if all("verse_bits" in r for r in recs):
        for r in recs:
            check_bits(r["verse_bits"], f"{curve_p}: step {r['step']}", allow_nonfinite=True)
        curve = np.array([r["verse_bits"] for r in recs], dtype=float)
        if curve.shape[1] != len(ids):
            raise SchemaError(f"{curve_p}: verse_bits length {curve.shape[1]} != {len(ids)} verses in {verse_p.name}")
    return Run(
        key=key,
        frac=np.array([r["step"] / total for r in recs], dtype=float),
        step=np.array([r["step"] for r in recs]),
        total_bits=np.array([np.nan if r["test_bits_total"] is None else r["test_bits_total"] for r in recs],
                            dtype=float),
        item_ids=ids,
        final_bits=final,
        item_tokens=tokens,
        item_curve=curve,
        n_params=float(meta.get("params", np.nan)),
        train_tokens=float(meta.get("train_tokens", np.nan)),
        # dev bits only when every checkpoint has a finite value: the trainer logs null without a dev split,
        # and argmin over NaNs would silently pick the first checkpoint as "dev-best"
        dev_bits=np.array([r["dev_bits_total"] for r in recs], dtype=float)
        if all(r.get("dev_bits_total") is not None for r in recs)
        and np.isfinite([r["dev_bits_total"] for r in recs]).all() else None,
        nonfinite_loss=_loss_nonfinite(meta, recs),
        cf_lossless=meta.get("cf_lossless"),
        recipe=recipe_mod.recipe_key(meta.get("config"), meta.get("amp")),
        data_sha=json.dumps(meta["data_sha256"], sort_keys=True) if meta.get("data_sha256") else "",
    )


def read_run(path: Path, root: Path, repo: Path | None = provenance.REPO, tag: str | None = None) -> Run:
    """``repo``: the git repository whose ``prereg-v1`` tag the run's commit is checked against (None: no check).
    ``tag``: that tag's commit, when the caller already resolved it."""
    key = RunKey.from_path(path, root)
    if path.is_dir():
        if tag is None and repo is not None:
            tag = provenance.tag_commit(repo)
        return _read_dir_run(path, key, tag, repo)
    return _read_jsonl_run(path, key)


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


@dataclass
class Results:
    """Tidy views of a results tree.

    curves: one row per run and checkpoint (whole held-out set).
    runs:   one row per run (final surprisal, learning-curve area, size covariates).
    items:  one row per run and held-out item at the final checkpoint (log2 bits; per-item
            normalized area when per-checkpoint verse bits were logged).
    """

    curves: pd.DataFrame
    runs: pd.DataFrame
    items: pd.DataFrame

    @property
    def arms(self) -> list[str]:
        return sorted(self.runs["arm"].unique())

    def natural(self) -> pd.DataFrame:
        """Runs on unmodified text (no counterfactual variant, no extra translation)."""
        return self.runs[self.runs["variant"].isna()]

    def registered(self) -> "Results":
        """Only the runs that enter the analysis under the failed-run rule (:func:`registered_runs`)."""
        runs = registered_runs(self.runs)
        keys = runs[RUN_COLS]
        keep = lambda d: d.merge(keys, on=RUN_COLS, how="inner")  # noqa: E731
        return Results(curves=keep(self.curves), runs=runs.reset_index(drop=True), items=keep(self.items))

    def counterfactual(self, arm: str = "bible") -> pd.DataFrame:
        """Counterfactual runs of ``arm`` (stored in ``arm`` or ``arm-cf``)."""
        r = self.runs
        return r[r["variant"].notna() & r["arm"].isin([arm, arm + CF_ARMS_SUFFIX])]


def load_results(root: str | Path, repo: str | Path | None = provenance.REPO) -> Results:
    """``repo``: git repository holding the ``prereg-v1`` tag (default: this code's checkout); run commits recorded in
    meta.json must descend from it once it exists. None skips the ancestry check (never for reported results)."""
    root = Path(root)
    repo = Path(repo) if repo is not None else None
    tag = provenance.tag_commit(repo) if repo is not None else None
    paths = find_runs(root)
    if not paths:
        raise FileNotFoundError(f"no runs under {root}/<arm>/<lang>/<tokenizer>/seed<k>[.jsonl]")
    curves, runs, items = [], [], []
    for p in paths:
        r = read_run(p, root, repo=repo, tag=tag)
        k = dict(zip(RUN_COLS, (r.key.arm, r.key.lang, r.key.tokenizer, r.key.seed)))
        base, variant = split_lang(r.key.lang)
        n = len(r.item_ids)
        mean_bits = r.total_bits / n
        curves.append(pd.DataFrame({**k, "step": r.step, "frac": r.frac, "total_bits": r.total_bits,
                                    "mean_item_bits": mean_bits}))
        log2b = np.log2(np.clip(r.final_bits, 1e-12, None))
        # prereg section 8: final surprisal above the run's own first checkpoint (the first trained one, at 5%;
        # step 0 is the untrained model, which almost any run beats)
        trained_idx = np.where(r.frac > 0)[0]
        failed = bool(len(trained_idx) > 1 and r.total_bits[-1] > r.total_bits[trained_idx[0]])
        # A NaN compares False above, so non-finite results are checked on their own: a training loss that is
        # not finite, or non-finite test bits at the final checkpoint (total or any verse), is a failed run.
        final_items = r.item_curve[-1] if r.item_curve is not None else r.final_bits
        if r.nonfinite_loss or not np.isfinite(r.total_bits[-1]) or not np.isfinite(r.final_bits).all() \
                or not np.isfinite(final_items).all():
            failed = True
        runs.append(dict(
            **k, base=base, variant=variant, n_items=n, n_checkpoints=int((r.frac > 0).sum()),
            final_bits=float(r.total_bits[-1]), final_bits_per_item=float(mean_bits[-1]),
            mean_log2_bits=float(log2b.mean()), auc_norm=float(normalized_auc(r.frac, mean_bits)),
            tokens_per_item=float(np.nanmean(r.item_tokens)) if np.isfinite(r.item_tokens).any() else np.nan,
            n_params=r.n_params, train_tokens=r.train_tokens, has_item_curves=r.item_curve is not None,
            flexive_lossless=(r.cf_lossless or {}).get("flexive_lossless"),
            recipe=r.recipe, data_sha=r.data_sha,
            failed=failed,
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
    res = Results(
        curves=pd.concat(curves, ignore_index=True),
        runs=pd.DataFrame(runs),
        items=pd.concat(items, ignore_index=True),
    )
    _check(res)
    return res


# Registered seeds per arm (prereg sections 3, 5 and 6; configs/expected_runs.yaml): Bible arm and extra translations
# 3, Bible counterfactual arm 5, scale arms 3 (UN 500 MB starts with seed 0; seeds 1-2 follow).
REGISTERED_SEEDS_BY_ARM = {"bible": 3, "bible-xt": 3, "bible-cf": 5, "un-5mb": 3, "un-50mb": 3, "un-500mb": 3,
                           "os-5mb": 3, "os-smax": 3}


def registered_runs(runs: pd.DataFrame) -> pd.DataFrame:
    """Apply the failed-run rule (prereg section 8) and return the runs that enter the analysis.

    A run whose loss is not finite or whose final test surprisal is above its first checkpoint is rerun once
    with the next unused seed (3, 4, ...). The replacement takes the failed run's place, so every language keeps
    the registered number of seeds. That number is set per arm as the most common seed count among run groups
    (arm, language, tokenizer) without a failed run. In each group the successful runs are taken in seed order up
    to that number; if too few succeeded, failed runs fill the remaining places and stay flagged (the language
    is reported as failed and kept, not silently dropped). Extra seeds beyond the registered number are not used.
    The rule allows one rerun per failed registered seed: the k failed runs among seeds 0 .. n-1 may be replaced
    by the next k seeds (n, n+1, ...); a failed rerun is not rerun again, so a later seed (e.g. seed 4 after
    seed 3 failed) is never used and the language is reported as failed.

    Adds ``slot`` (0, 1, ... in seed order among the runs used; the gates pair seeds by slot) and ``rerun``
    (the run replaces a failed one).
    """
    if runs.empty:
        return runs.assign(slot=pd.Series(dtype=int), rerun=pd.Series(dtype=bool))
    group = ["arm", "lang", "tokenizer"]
    clean = runs.groupby(group).filter(lambda g: not g["failed"].any())
    n_reg = clean.groupby(group)["seed"].nunique().groupby(level="arm").agg(lambda s: int(s.mode().max()))
    # Arms with a registered seed count use it, not the most common count so far: while results arrive (or while
    # UN 500 MB has seed 0 only and seeds 1-2 follow), the mode can be lower than the registered count and would
    # silently drop finished seeds.
    for a in n_reg.index:
        if a in REGISTERED_SEEDS_BY_ARM:
            n_reg[a] = REGISTERED_SEEDS_BY_ARM[a]
    out = []
    for key, g in runs.groupby(group, sort=False):
        n = int(n_reg.get(key[0], g["seed"].nunique()))
        g = g.sort_values("seed")
        reg = g[g["seed"] < n]
        # one rerun per failed registered seed, taken from the next seeds in order
        g = pd.concat([reg, g[g["seed"] >= n].head(int(reg["failed"].sum()))])
        ok, bad = g[~g["failed"]], g[g["failed"]]
        used = pd.concat([ok.head(n), bad.head(max(0, n - len(ok)))]).sort_values("seed")
        # Registered seeds are 0 .. n-1; a successful run with a higher seed is a replacement.
        used = used.assign(slot=range(len(used)), rerun=(~used["failed"]) & (used["seed"] >= n))
        out.append(used)
    return pd.concat(out).sort_index()


def _check(res: Results) -> None:
    _check_recipes(res.runs)
    _check_data(res.runs)
    for (arm, tok), g in res.runs.groupby(["arm", "tokenizer"]):
        if g["n_items"].nunique() > 1:
            warnings.warn(f"arm={arm} tokenizer={tok}: runs have different numbers of held-out items "
                          f"{sorted(g['n_items'].unique())}; verse-level models use the shared items", stacklevel=3)
    bad = res.runs[res.runs["failed"]]
    if len(bad):
        warnings.warn("runs whose final test surprisal is above their first checkpoint (prereg section 8: "
                      f"rerun once with the next seed): {bad[RUN_COLS].to_dict('records')}", stacklevel=3)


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


def _check_recipes(runs: pd.DataFrame) -> None:
    """prereg §3: one recipe per arm. Every run of an (arm, tokenizer) that recorded its config must have used the
    same one, in every language and seed; pilot arms (``<arm>-dev``) vary settings on purpose and are skipped."""
    if "recipe" not in runs:
        return
    for (arm, tok), g in runs.groupby(["arm", "tokenizer"]):
        if arm.endswith("-dev"):
            continue
        g = g[g["recipe"] != "{}"]
        if g["recipe"].nunique() > 1:
            labels = {f"{r.lang}/seed{r.seed}": r.recipe for r in g.itertuples()}
            by_recipe = g.groupby("recipe")[["lang", "seed"]].apply(
                lambda d: [f"{a}/seed{b}" for a, b in zip(d["lang"], d["seed"])][:5]).tolist()
            raise SchemaError(
                f"arm={arm} tokenizer={tok}: runs used {g['recipe'].nunique()} different training recipes "
                f"(differing settings: {recipe_mod.differing(labels)}; e.g. {by_recipe}); prereg §3 fixes one recipe "
                "for every language and seed of an arm")


def _check_data(runs: pd.DataFrame) -> None:
    """Every run of one arm and language (all seeds, reruns and both tokenizers) must have trained and been scored
    on the same data. Runs record its sha256 (meta ``data_sha256``); a mismatch means part of a language was
    trained on an older build (e.g. counterfactual text rendered before a renderer fix) and must be retrained."""
    if "data_sha" not in runs:
        return
    for (arm, lang), g in runs.groupby(["arm", "lang"]):
        g = g[g["data_sha"] != ""]
        if g["data_sha"].nunique() > 1:
            by = g.groupby("data_sha")[["tokenizer", "seed"]].apply(
                lambda d: [f"{t}/seed{s}" for t, s in zip(d["tokenizer"], d["seed"])]).tolist()
            raise SchemaError(f"arm={arm} lang={lang}: runs trained or scored on {len(by)} different data builds "
                              f"(groups {by}); retrain the runs on the older build")
