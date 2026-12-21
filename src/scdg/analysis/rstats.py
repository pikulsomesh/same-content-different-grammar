"""Run the registered R models (``confirmatory.R``) and read their JSON output."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

R_SCRIPT = Path(__file__).with_name("confirmatory.R")


def r_available() -> bool:
    if shutil.which("Rscript") is None:
        return False
    probe = subprocess.run(["Rscript", "-e", "library(lme4); library(lmerTest); library(jsonlite)"],
                           capture_output=True, text=True)
    return probe.returncode == 0


def run_confirmatory(model_dir: Path, out_json: Path, timeout: int = 6 * 3600) -> dict:
    if not r_available():
        return dict(status="skipped", reason="Rscript with lme4, lmerTest and jsonlite not found; the registered "
                                              "models run in R only (prereg section 7)")
    p = subprocess.run(["Rscript", str(R_SCRIPT), str(model_dir), str(out_json)], capture_output=True, text=True,
                       timeout=timeout)
    if p.returncode != 0:
        return dict(status="failed", stderr=p.stderr[-4000:])
    out = json.loads(out_json.read_text())
    out["status"] = "ok"
    return out


POWER_SCRIPT = Path(__file__).with_name("power.R")


def run_power(repo: Path, out_json: Path, n_sim: int = 500, seed: int = 20261221, timeout: int = 6 * 3600) -> dict:
    """Simulate H1/H2 verdict rates on the real confirmatory language sample (reviewer item C3)."""
    from .export import EXCLUDE_CONFIRMATORY
    from .languages import build

    lt = build(repo)
    lt = lt[~lt["lang"].isin(EXCLUDE_CONFIRMATORY)]
    out_json = Path(out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    csv = out_json.with_suffix(".languages.csv")
    lt[["lang", "family", "word_order", "morphology", "script_type", "byte_premium", "translation_style"]] \
        .to_csv(csv, index=False)
    p = subprocess.run(["Rscript", str(POWER_SCRIPT), str(csv), str(out_json), str(n_sim), str(seed)],
                       capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-4000:])
    return json.loads(out_json.read_text())


def power_markdown(res: dict) -> str:
    d = res["design"]
    lines = [f"Design: {d['n_langs']} languages in {d['n_families']} families; SOV {d['n_sov']} vs SVO {d['n_svo']}; "
             f"agglutinative {d['n_agglutinative']} vs fusional {d['n_fusional']}; SESOI ±{d['sesoi']} log2 bits.", ""]
    for h, label in (("H1", "H1 word order (SOV vs SVO)"), ("H2", "H2 morphology (agglutinative vs fusional)")):
        lines += [f"**{label}**", "",
                  "| true effect | residual SD | family SD | P(supported) | P(refuted) | median 90% CI width | median 95% CI width |",
                  "|---|---|---|---|---|---|---|"]
        for r in res[h]:
            lines.append(f"| {r['beta']:.3f} | {r['sd_lang']:.2f} | {r['sd_fam']:.3f} | {r['p_supported']:.3f} | "
                         f"{r['p_refuted']:.3f} | {r['median_ci90_width']:.3f} | {r['median_ci95_width']:.3f} |")
        lines.append("")
    lines.append(res["note"])
    return "\n".join(lines)
