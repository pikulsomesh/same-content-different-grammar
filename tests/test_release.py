import csv
import json
import os
import subprocess
import sys

import pytest

from conftest import ROOT
from scdg.release import licenses as L
from scdg.release.anonymize import anonymize
from scdg.release.export import find_runs, stage


@pytest.mark.parametrize(
    "text,cls",
    [
        ("CC BY-SA 4.0", L.CC_BY_SA),
        ("CC BY 4.0", L.CC_BY),
        ("CC BY 3.0 BR", L.CC_BY),
        ("CC BY-ND 4.0", L.CC_BY_ND),
        ("CC BY-NC-ND 4.0", L.CC_BY_NC_ND),
        ("by-nc", L.CC_BY_NC),
        ("Public domain", L.PUBLIC_DOMAIN),
        ("Believed public domain (verify)", L.UNKNOWN),
        ("Unknown (verify)", L.UNKNOWN),
        ("Attribution required (copyright expired)", L.ATTRIBUTION_ONLY),
        ("", L.UNKNOWN),
    ],
)
def test_classify(text, cls):
    assert L.classify(text) == cls


def _write_selection(path, rows):
    cols = ["lang", "source", "translation_id", "title", "year", "license"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(dict(zip(cols, r)))


def test_audit_stricter_license_wins_and_overrides(tmp_path):
    sel = tmp_path / "selection.csv"
    _write_selection(sel, [
        ("eng", "ebible", "engfbv", "FBV", "2018", "CC BY-SA 4.0"),
        ("tur", "ebible", "turytc", "YTC", "2024", "CC BY 4.0"),  # licences.tsv says ND: stricter wins
        ("fin", "bible-corpus", "Finnish", "1938", "1938", "Believed public domain (verify)"),
        ("zul", "bible-corpus", "Zulu-NT", "Zulu", "", "Unknown (verify)"),
    ])
    tsv = tmp_path / "licences.tsv"
    tsv.write_text(
        "ID\tLicence Type\tLicence Version\tCopyright Holder\n"
        "engfbv\tby-sa\t4.0\t\nturytc\tby-nd\t4.0\tSomeone\n",
        encoding="utf-8",
    )
    over = tmp_path / "over.csv"
    over.write_text("lang,license_text,copyright_holder,evidence,checked\nfin,Public domain,,x,2026-12-20\n")
    rows = {r.lang: r for r in L.audit_bible_selection(sel, tsv, over)}
    assert rows["eng"].release == "weights+metrics" and rows["eng"].ebible_check == "agrees"
    assert rows["tur"].release == "metrics-only" and rows["tur"].ebible_check.startswith("differs")
    assert rows["fin"].release == "weights+metrics"
    assert rows["zul"].release == "weights-pending"


def test_committed_audit_is_consistent():
    audit = L.load_audit(ROOT / "release" / "bible_licenses.csv")
    assert sum("__" not in lang for lang in audit) == 50
    for lang, r in audit.items():
        cls = r["license_class"]
        assert r["release"] == ("weights+metrics" if L.weights_allowed(cls) else
                                "weights-pending" if cls == L.UNKNOWN else "metrics-only"), lang
        assert not (L.weights_allowed(cls) and ("ND" in r["license_text"] or "NC" in r["license_text"])), lang


def test_run_license_arms():
    audit = {"tha": {"license_class": L.CC_BY_NC_ND, "title": "Thai KJV", "source": "ebible",
                     "translation_id": "thaKJV", "license_text": "CC BY-NC-ND 4.0", "copyright_holder": ""}}
    assert L.run_license("bible", "tha", audit)["release"] == "metrics-only"
    assert L.run_license("bible", "xxx", audit)["release"] == "weights-pending"
    assert L.run_license("un", "fr")["weights_license"] == "cc-by-4.0"
    assert L.run_license("opensubs", "tr")["release"] == "metrics-only"
    assert L.run_license("os-50MB", "tr")["release"] == "metrics-only"
    assert L.run_license("un-500MB", "ar")["release"] == "weights+metrics"


@pytest.fixture(scope="module")
def runs_root(tmp_path_factory):
    pytest.importorskip("torch")
    pytest.importorskip("safetensors")
    from scdg.toy import write_toy_corpus
    from scdg.train import main as train_main

    tmp = tmp_path_factory.mktemp("release")
    dirs = write_toy_corpus(tmp / "data")
    lang, d = next(iter(dirs.items()))
    for arm in ("smoke", "bible"):
        train_main([
            "--data", str(d), "--tokenizer", "bpe", "--seed", "0", "--lang", lang,
            "--config", str(ROOT / "configs" / "smoke.yaml"), "--backend", "torch", "--max-steps", "4",
            "--out", str(tmp / "results" / arm / lang / "bpe" / "seed0"), "--keep-checkpoint",
        ])
    return tmp, lang


def test_stage_respects_license(runs_root, tmp_path):
    tmp, lang = runs_root
    runs = find_runs(tmp / "results")
    assert {(r.arm, r.lang, r.tokenizer, r.seed) for r in runs} == {("smoke", lang, "bpe", 0), ("bible", lang, "bpe", 0)}
    audit = {lang: {"license_class": L.CC_BY_NC_ND, "title": "T", "source": "ebible", "translation_id": "t",
                    "license_text": "CC BY-NC-ND 4.0", "copyright_holder": ""}}
    plan = stage(tmp / "results", tmp_path / "st", bible_audit=audit)
    staged = {(r["arm"], r["weights_staged"]) for r in plan["runs"]}
    assert staged == {("smoke", True), ("bible", False)}
    assert list(plan["models"]) == [f"scdg-smoke-{lang}"]
    model_dir = tmp_path / "st" / "models" / f"scdg-smoke-{lang}"
    assert not (tmp_path / "st" / "models" / f"scdg-bible-{lang}").exists()
    # metrics for both runs, weights only where allowed, no optimizer state anywhere
    ds = tmp_path / "st" / "datasets" / "scdg-results"
    assert (ds / "runs" / "bible" / lang / "bpe" / "seed0" / "verse_bits.tsv").exists()
    assert not list((tmp_path / "st").rglob("*.pt"))
    card = (model_dir / "README.md").read_text()
    assert "license: cc-by-4.0" in card and "$" not in card.split("```")[0]
    assert "$" not in (ds / "README.md").read_text()

    import torch
    from scdg.release.export import load_released

    model = load_released(model_dir / "bpe-seed0")
    assert model(torch.zeros(1, 3, dtype=torch.long)).shape[-1] == json.loads(
        (model_dir / "bpe-seed0" / "config.json").read_text())["model"]["vocab_size"]


def test_hf_push_dry_run_and_upload_guard(runs_root, tmp_path):
    tmp, _ = runs_root
    script = str(ROOT / "scripts" / "release" / "hf_push.py")
    env = {k: v for k, v in os.environ.items() if k != "HF_TOKEN"}
    base = [sys.executable, script, "--runs", str(tmp / "results"), "--staging", str(tmp_path / "st")]
    out = subprocess.run(base, capture_output=True, text=True, env=env)
    assert out.returncode == 0 and "nothing uploaded" in out.stdout
    out = subprocess.run(base + ["--namespace", "someone", "--upload"], capture_output=True, text=True, env=env)
    assert out.returncode != 0 and "nothing uploaded" in out.stderr


def test_anonymize(tmp_path):
    repo = tmp_path / "repo"
    (repo / "paper").mkdir(parents=True)
    (repo / "README.md").write_text(
        "By Somesh Mohapatra. Code: https://github.com/pikulsomesh/same-content-different-grammar\n")
    (repo / "paper" / "main.tex").write_text("\\author{Somesh Mohapatra}")
    (repo / "notes.md").write_text("Somesh (Dec 20): keep going\n")
    files = ["README.md", "paper/main.tex", "notes.md"]
    rep = anonymize(repo, tmp_path / "anon", ROOT / "release" / "anon_terms.txt", files=files)
    assert not rep.leaks
    text = (tmp_path / "anon" / "README.md").read_text()
    assert "anonymous.4open.science/r/scdg" in text and "Somesh" not in text
    assert not (tmp_path / "anon" / "paper").exists()
    assert rep.zip_bytes > 0

    (repo / "blob.bin").write_bytes(b"\xff\xfe pikulsomesh \x00")
    rep = anonymize(repo, tmp_path / "anon2", ROOT / "release" / "anon_terms.txt", files=files + ["blob.bin"])
    assert any("blob.bin" in leak for leak in rep.leaks) and rep.zip_bytes == 0


def test_repository_anonymizes_cleanly(tmp_path):
    rep = anonymize(ROOT, tmp_path / "anon", ROOT / "release" / "anon_terms.txt", make_zip=False)
    assert not rep.leaks, rep.leaks


def test_audit_matches_selection():
    sel = ROOT / "data" / "bible" / "selection.csv"
    if not sel.exists():
        pytest.skip("Bible selection not in this checkout")
    over = ROOT / "release" / "license_overrides.csv"
    rows = {r.lang: r for r in L.audit_bible_selection(sel, None, over)}
    xt = ROOT / "data" / "bible" / "extra_translations.csv"
    if xt.exists():
        rows.update({r.lang: r for r in L.audit_bible_selection(xt, None, over)})
    committed = L.load_audit(ROOT / "release" / "bible_licenses.csv")
    assert set(rows) == set(committed), "re-run scripts/release/audit_licenses.py"
    for lang, r in rows.items():
        assert (r.translation_id, r.license_text) == (committed[lang]["translation_id"], committed[lang]["license_text"]), (
            f"{lang}: selection changed; re-run scripts/release/audit_licenses.py")
