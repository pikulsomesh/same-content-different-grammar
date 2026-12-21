"""One command from a fresh clone to every number in the paper.

    python scripts/reproduce.py --smoke              # 2-minute end-to-end check on a toy corpus
    python scripts/reproduce.py --arm bible          # Bible arm: data -> 300 runs -> figures -> release dry run
    python scripts/reproduce.py --arm bible --print  # show the commands without running them
    python scripts/reproduce.py --from-results DIR   # rebuild figures from the released results dataset

Stages run in order and each one skips work that is already done (a run whose final checkpoint is in
``results/`` is not retrained), so the command can be re-run after an interruption. The full Bible arm
is about 300 CPU-hours sequentially; ``.github/workflows/train-matrix.yml`` runs the same commands in
parallel on GitHub runners. Stages whose code has not landed yet say so and are skipped.
"""

from __future__ import annotations

import os
import argparse
import csv
import importlib.util
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
SEEDS = (0, 1, 2)
TOKENIZERS = ("bpe", "byte")


def sh(cmd: list[str], dry: bool) -> None:
    print("$ " + " ".join(shlex.quote(c) for c in cmd), flush=True)
    if not dry:
        subprocess.run(cmd, cwd=ROOT, check=True)


def run_done(out: Path) -> bool:
    # the trainer writes verse_bits.tsv only at the final evaluation
    return (out / "verse_bits.tsv").exists()


def bible_langs(only: list[str] | None) -> list[str]:
    sel = ROOT / "data" / "bible" / "selection.csv"
    if not sel.exists():
        sys.exit("data/bible/selection.csv is missing: the Bible data pipeline has not landed in this checkout")
    with open(sel, newline="", encoding="utf-8") as f:
        langs = [r["lang"] for r in csv.DictReader(f)]
    return [l for l in langs if not only or l in only]


def stage_data_bible(a) -> None:
    script = ROOT / "data" / "bible" / "prepare_bible.py"
    if not script.exists():
        print("[data] data/bible/prepare_bible.py not in this checkout; skipped")
        return
    sh([PY, str(script)], a.print)


def stage_train(a, arm: str, config: str, data_root: Path, langs: list[str]) -> None:
    for lang in langs:
        for tok in a.tokenizers:
            for seed in a.seeds:
                out = ROOT / "results" / arm / lang / tok / f"seed{seed}"
                if run_done(out) and not a.force:
                    continue
                sh([PY, "-m", "scdg.train", "--config", config, "--data", str(data_root / lang), "--lang", lang,
                    "--tokenizer", tok, "--seed", str(seed), "--out", str(out),
                    "--workdir", str(ROOT / "checkpoints" / arm / lang / tok / f"seed{seed}"),
                    "--keep-checkpoint"], a.print)


def analysis_cmd(results: Path, languages: str) -> list[str]:
    """``python -m scdg.analysis build``: tables, gates, registered models, figures and report."""
    return [PY, "-m", "scdg.analysis", "build", "--results", str(results), "--languages", languages,
            "--out", str(ROOT / "figures")]


def stage_figures(a, results: Path) -> None:
    if importlib.util.find_spec("scdg") and _has("scdg.analysis"):
        sh(analysis_cmd(results, a.languages), a.print)
        return
    print("[figures] analysis pipeline not in this checkout yet; skipped")


def _has(mod: str) -> bool:
    try:
        return importlib.util.find_spec(mod) is not None
    except ModuleNotFoundError:
        return False


def stage_release(a, runs: Path, weights: Path | None) -> None:
    cmd = [PY, str(ROOT / "scripts" / "release" / "hf_push.py"), "--runs", str(runs)]
    if weights:
        cmd += ["--weights", str(weights)]
    sh(cmd, a.print)


def smoke(a) -> None:
    """Toy corpus -> train both tokenizers -> stage the release -> build the anonymous mirror."""
    from scdg.toy import write_toy_corpus

    tmp = Path(tempfile.mkdtemp(prefix="scdg-repro-"))
    dirs = write_toy_corpus(tmp / "data")
    os.environ["SCDG_ALLOW_UNTAGGED_TEST"] = "1"  # toy corpus only; real-data runs stay guarded
    for lang, d in dirs.items():
        for tok in TOKENIZERS:
            sh([PY, "-m", "scdg.train", "--config", str(ROOT / "configs" / "smoke.yaml"), "--data", str(d),
                "--lang", lang, "--tokenizer", tok, "--seed", "0", "--backend", a.backend,
                "--out", str(tmp / "results" / "smoke" / lang / tok / "seed0"), "--keep-checkpoint"], a.print)
    sh([PY, str(ROOT / "scripts" / "release" / "hf_push.py"), "--runs", str(tmp / "results"),
        "--staging", str(tmp / "staging"), "--require-weights"], a.print)
    sh([PY, str(ROOT / "scripts" / "release" / "anonymize.py"), "--out", str(tmp / "anon")], a.print)
    print(f"smoke reproduction passed; outputs in {tmp}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--arm", choices=["bible"], default=None)
    p.add_argument("--from-results", default=None)
    p.add_argument("--stages", nargs="*", default=["data", "train", "figures", "release"])
    p.add_argument("--langs", nargs="*", default=None)
    p.add_argument("--seeds", nargs="*", type=int, default=list(SEEDS))
    p.add_argument("--tokenizers", nargs="*", default=list(TOKENIZERS))
    p.add_argument("--backend", default="torch", choices=["torch", "mlx"])
    p.add_argument("--languages", default="auto",
                   help="language table for the analysis: a CSV, or 'auto' to build it from typology/data and "
                        "data/bible/selection.csv")
    p.add_argument("--force", action="store_true", help="retrain runs that are already finished")
    p.add_argument("--print", action="store_true", help="print commands only")
    a = p.parse_args(argv)

    if a.smoke:
        smoke(a)
        return 0
    if a.from_results:
        stage_figures(a, Path(a.from_results))
        return 0
    if a.arm == "bible":
        if "data" in a.stages:
            stage_data_bible(a)
        if "train" in a.stages:
            stage_train(a, "bible", str(ROOT / "configs" / "bible.yaml"), ROOT / "data" / "processed" / "bible",
                        bible_langs(a.langs))
        if "figures" in a.stages:
            stage_figures(a, ROOT / "results")
        if "release" in a.stages:
            stage_release(a, ROOT / "results", ROOT / "checkpoints")
        return 0
    p.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
