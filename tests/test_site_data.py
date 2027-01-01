"""The results website's data file matches the registered verdicts, and every value the pages ask for exists."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def _data() -> dict:
    return json.loads((DOCS / "data" / "results.json").read_text(encoding="utf-8"))


def test_verdicts_match_register():
    d = _data()
    reg = (DOCS / "generated" / "VERDICTS.md").read_text(encoding="utf-8")
    table = reg.split("## Primary verdicts", 1)[1].split("\n## ", 1)[0]
    rows = dict(re.findall(r"^\| (H\w+) \| ([a-z ]+) \|", table, re.MULTILINE))
    assert rows, "no primary verdicts found in VERDICTS.md"
    site = {h["id"]: h["verdict"] for h in d["hypotheses"]}
    assert site == rows
    assert d["meta"]["generated"] in reg


def test_pages_only_ask_for_known_values():
    site_js = (DOCS / "assets" / "site.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'V\["([^"]+)"\]', site_js)) | set(re.findall(r"V\.(\w+) =", site_js))
    keys |= {f"h1b.{v}.{s}" for v in ("xov", "sov", "consistent_head_final", "parsenoise", "localshuffle_p25",
                                      "localshuffle_p10", "localshuffle") for s in (5, 50, 500)} | {"G1a", "G1b", "G2", "G3"}
    for page in DOCS.glob("*.html"):
        for k in re.findall(r'data-v="([^"]+)"', page.read_text(encoding="utf-8")):
            assert k in keys, f"{page.name} asks for unknown value {k}"


def test_data_covers_every_language_and_edit():
    d = _data()
    assert len([lang for lang in d["languages"] if lang["bpe"]]) == 50
    assert {r["variant"] for r in d["counterfactual"]["rows"] if r["confirmatory"]} >= {"sov", "vso", "romanize"}
    assert d["h1b"]["series"][0]["variant"] == "xov"
    assert d["negative"] and d["gates"]["checks"]


def test_no_identifying_links_outside_config():
    for page in list(DOCS.glob("*.html")) + [DOCS / "assets" / "site.js"]:
        assert "github.com/pikulsomesh" not in page.read_text(encoding="utf-8").replace(
            "howpublished = {\\url{https://github.com/pikulsomesh", ""), page.name
