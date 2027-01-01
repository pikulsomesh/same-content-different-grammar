#!/usr/bin/env python3
"""Build the collaborator package: everything needed to take over the study without any other access.

    python scripts/handoff/build_collaborator_package.py --handoff-zip ZIP --actions DIR --bible DIR \
        [--text-policy open|all|none] [--mac DIR] --out DIR

Layout of <out>/scdg-collaborator-<date>/ (zipped next to it):

  README.md                      start here (what is where, how to rebuild, licences)
  handoff/                       the handoff bundle (papers, HANDOFF/NEGATIVE_RESULTS/DECISIONS, outside notes)
  repo/scdg.bundle               the whole git repository, every branch and tag (`git clone scdg.bundle`)
  runs/run_manifest.csv          one row per committed run (arm, language, tokenizer, seed, size, data hashes, commit)
  runs/actions/                  GitHub Actions run and job tables, and every job log (gzip)
  data/bible/                    processed Bible text for the languages the chosen text policy allows
  data/<other>/                  UN, OpenSubtitles text and weights copied from --mac, if given
  LICENSES.md                    what may be redistributed, per source

Training text follows --text-policy: "open" = public-domain, CC BY and CC BY-SA Bible texts (and UN text, CC BY-like
terms with acknowledgement) only; "all" = every processed text (private sharing; the owner takes the licence risk);
"none" = no text, rebuild scripts only.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPEN = {"public-domain", "cc-by", "cc-by-sa", "attribution-terms"}


def sh(*cmd, cwd=ROOT):
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run(list(map(str, cmd)), cwd=cwd, check=True)


def licences() -> dict[str, str]:
    with open(ROOT / "release/bible_licenses.csv", newline="", encoding="utf-8") as fh:
        out = {r["lang"]: r["license_class"] for r in csv.DictReader(fh)}
    with open(ROOT / "data/bible/extra_translations.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):  # second translations carry their own licence
            t = r["license"].lower().replace(" ", "-")
            out[r["lang"]] = ("public-domain" if t.startswith("public-domain") else "cc-by-sa" if t.startswith("cc-by-sa")
                              else "cc-by" if t.startswith("cc-by-4") or t == "cc-by" else t)
    return out


def base_lang(name: str) -> str:
    return name.split("__")[0].removesuffix("-latn")


def run_manifest(out: Path) -> int:
    rows = []
    for meta in sorted((ROOT / "results").glob("*/*/*/seed*/meta.json")):
        arm, lang, tok, seed = meta.parts[-5:-1]
        m = json.loads(meta.read_text())
        cfg = m.get("config") or {}
        rows.append(dict(arm=arm, lang=lang, tokenizer=tok, seed=seed.removeprefix("seed"), params=m.get("params"),
                         train_tokens=m.get("train_tokens"), train_bytes=m.get("train_bytes"),
                         test_units=m.get("test_verses"), total_steps=m.get("total_steps"),
                         epochs=(cfg.get("train") or {}).get("epochs"), device=m.get("device"),
                         backend=m.get("backend"), train_step=m.get("train_step"), eval_split=m.get("eval_split"),
                         git_sha=m.get("git_sha"), data_sha256=json.dumps(m.get("data_sha256"), sort_keys=True),
                         has_verse_bits=(meta.parent / "verse_bits.tsv").is_file(),
                         path=str(meta.parent.relative_to(ROOT))))
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--handoff-zip", type=Path, required=True)
    ap.add_argument("--actions", type=Path, required=True, help="output of archive_actions_logs.py")
    ap.add_argument("--bible", type=Path, required=True, help="prepare_bible.py --out directory")
    ap.add_argument("--text-policy", choices=["open", "all", "none"], default="open")
    ap.add_argument("--mac", type=Path, help="directory with weights/ and data/ copied from the Mac Mini")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    name = f"scdg-collaborator-{dt.date.today().isoformat()}"
    pkg = a.out / name
    if pkg.exists():
        shutil.rmtree(pkg)
    (pkg / "repo").mkdir(parents=True)
    (pkg / "runs").mkdir()
    with zipfile.ZipFile(a.handoff_zip) as z:
        z.extractall(pkg / "handoff")
    sh("git", "bundle", "create", pkg / "repo/scdg.bundle", "--all")
    n = run_manifest(pkg / "runs/run_manifest.csv")
    shutil.copytree(a.actions, pkg / "runs/actions")
    lic = licences()
    kept, held = [], []
    if a.text_policy != "none":
        dst = pkg / "data/bible"
        dst.mkdir(parents=True)
        for f in ("split_manifest.json", "units.tsv", "align_report.json"):
            if (a.bible / f).is_file():
                shutil.copy2(a.bible / f, dst / f)
        for d in sorted(p for p in a.bible.iterdir() if p.is_dir() and p.name != "aligned"):
            ok = a.text_policy == "all" or lic.get(d.name, lic.get(base_lang(d.name), "unknown")) in OPEN
            (kept if ok else held).append(d.name)
            if ok:
                shutil.copytree(d, dst / d.name)
    if a.mac:
        for sub in sorted(p for p in a.mac.iterdir() if p.is_dir()):
            shutil.copytree(sub, pkg / sub.name, dirs_exist_ok=True)
    shutil.copy2(ROOT / "release/LICENSES.md", pkg / "LICENSES.md")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    readme = f"""# Same Content, Different Grammar: collaborator package

Built {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC from commit `{commit}`.

## Start here
1. `handoff/` holds the final papers (PDF and arXiv source), `HANDOFF.md`, `NEGATIVE_RESULTS.md`, `DECISIONS.md`,
   the registered verdicts, and the notes and documents that live outside git. Read its README first.
2. `repo/scdg.bundle` is the whole repository, every branch and tag: `git clone repo/scdg.bundle scdg`.
   `results/` in it holds every run's `meta.json` (config, data hashes, commit), `curve.jsonl` (every checkpoint)
   and `verse_bits.tsv` (bits per held-out unit). The `progress` branch holds the last analysis build.
3. `runs/run_manifest.csv` lists the {n} committed runs. `runs/actions/` has every GitHub Actions run and job of the
   training and data workflows (`runs.csv`, `jobs.csv`) with each job's full log under `logs/`.

## Data
- Bible (`data/bible/`, text policy "{a.text_policy}"): {len(kept)} texts included: {", ".join(kept) or "none"}.
  Not included (licence): {", ".join(held) or "none"}. Rebuild any of them, byte-identical to what the models were
  trained on (checked against every run's `data_sha256`): `python data/bible/prepare_bible.py all`.
- Counterfactual Bible and UN variants: rebuilt from the texts by `scripts/launch/build_cf.sh` and the
  `un-counterfactual.yml` workflow (Stanza parses).
- UN Parallel Corpus and OpenSubtitles: {"copied from the Mac Mini into this package, see data/" if a.mac else "UN slices: GitHub release `data-un-v1` of the repository (UN acknowledgement required); OpenSubtitles: not redistributed, rebuild with data/nway/ (see data/README.md)"}.
- Synthetic corpus: unfinished (42,076 documents, never trained on); it stays on the owner's Google Drive.
- Weights: {"in weights/ (only runs whose source licence allows it)" if a.mac else "not in this zip: the GitHub release `weights-v1` of the repository has every licence-allowed model (one zip per arm and language, with SHA256SUMS.txt and weights_index.csv); OpenSubtitles models were never kept (metrics only)"}.

See LICENSES.md before passing any text or weights on.
"""
    (pkg / "README.md").write_text(readme, encoding="utf-8")
    zp = shutil.make_archive(str(a.out / name), "zip", a.out, name)
    print(f"wrote {zp} ({Path(zp).stat().st_size / 1e6:.0f} MB); {n} runs; bible kept {len(kept)}, held {len(held)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
