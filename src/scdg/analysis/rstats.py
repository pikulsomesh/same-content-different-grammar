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
