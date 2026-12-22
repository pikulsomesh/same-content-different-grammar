"""License policy: which artefacts may be published for each training source.

Policy (decided for the open release; see ``release/LICENSES.md``):

* Raw or processed training text is never redistributed by this project. Rebuild scripts are.
* Metrics (learning curves, per-verse bits) carry no source text and are released for every run.
* Model weights and the BPE tokenizer (whose vocabulary is learned from the text) are released only
  when the training text is public domain, CC BY or CC BY-SA. Whether trained weights are
  "adapted material" under the NoDerivatives clause is legally unsettled, so ND, NC and unknown
  licenses get metrics only.
* Weights from CC BY-SA text are released under CC BY-SA 4.0 (ShareAlike, conservative);
  weights from public-domain or CC BY text under CC BY 4.0, with the source attribution in the card.
"""

from __future__ import annotations

import csv
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

PUBLIC_DOMAIN = "public-domain"
CC_BY = "cc-by"
CC_BY_SA = "cc-by-sa"
CC_BY_ND = "cc-by-nd"
CC_BY_NC = "cc-by-nc"
CC_BY_NC_SA = "cc-by-nc-sa"
CC_BY_NC_ND = "cc-by-nc-nd"
APACHE_2 = "apache-2.0"
ATTRIBUTION_ONLY = "attribution-terms"  # e.g. UN corpus: free use, acknowledge the source
NO_LICENSE = "no-license"  # e.g. OpenSubtitles via OPUS: no license granted
UNKNOWN = "unknown"

WEIGHTS_OK = {PUBLIC_DOMAIN, CC_BY, CC_BY_SA, APACHE_2, ATTRIBUTION_ONLY}

# Hugging Face license identifiers for the released weights.
WEIGHTS_LICENSE = {
    PUBLIC_DOMAIN: "cc-by-4.0",
    CC_BY: "cc-by-4.0",
    ATTRIBUTION_ONLY: "cc-by-4.0",
    CC_BY_SA: "cc-by-sa-4.0",
    APACHE_2: "apache-2.0",
}


def classify(text: str) -> str:
    """Map a free-text license (eBible ``licences.tsv`` or our selection CSV) to a class."""
    t = (text or "").strip().lower()
    if not t:
        return UNKNOWN
    if "verify" in t or "unclear" in t or "unknown" in t or "claimed" in t:
        return UNKNOWN
    if "attribution required" in t:
        return ATTRIBUTION_ONLY
    if "public domain" in t:
        return PUBLIC_DOMAIN
    if "apache" in t:
        return APACHE_2
    t = re.sub(r"^cc[\s-]*", "", t)
    t = re.sub(r"[\s_]+", "-", t)
    parts = set(re.findall(r"\b(by|sa|nd|nc)\b", t))
    if not parts or "by" not in parts:
        return UNKNOWN
    if "nc" in parts:
        if "nd" in parts:
            return CC_BY_NC_ND
        return CC_BY_NC_SA if "sa" in parts else CC_BY_NC
    if "nd" in parts:
        return CC_BY_ND
    if "sa" in parts:
        return CC_BY_SA
    return CC_BY


def weights_allowed(license_class: str) -> bool:
    return license_class in WEIGHTS_OK


@dataclass
class SourceLicense:
    lang: str
    source: str
    translation_id: str
    title: str
    year: str
    license_text: str
    license_class: str
    copyright_holder: str
    ebible_check: str  # agrees | differs: ... | not-in-licences.tsv | n/a
    release: str  # weights+metrics | metrics-only | weights-pending (license still being checked)

    def as_row(self) -> dict:
        return asdict(self)


def _release_tier(cls: str, license_text: str) -> str:
    if weights_allowed(cls):
        return "weights+metrics"
    if cls == UNKNOWN:
        return "weights-pending"
    return "metrics-only"


def load_ebible_licences(path: str | Path) -> dict[str, dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return {r["ID"]: r for r in csv.DictReader(f, delimiter="\t")}


def _ebible_text(r: dict) -> str:
    kind, ver = r.get("Licence Type", ""), r.get("Licence Version", "")
    if kind.lower() in ("public domain", "unknown"):
        return kind
    return f"CC {kind.upper()} {ver}".strip()


def load_overrides(path: str | Path | None) -> dict[str, dict]:
    """Per-language license findings that replace the selection's text (``release/license_overrides.csv``)."""
    if not path or not Path(path).exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["lang"]: r for r in csv.DictReader(f)}


def audit_bible_selection(
    selection_csv: str | Path, licences_tsv: str | Path | None = None, overrides: str | Path | None = None
) -> list[SourceLicense]:
    """One row per language: the license of the chosen text and what we may release from it.

    ``licences_tsv`` is BibleNLP/ebible ``metadata/licences.tsv`` at the pinned commit. When given,
    every eBible row is cross-checked against it and a disagreement is reported (the stricter of the
    two classes wins).
    """
    lic = load_ebible_licences(licences_tsv) if licences_tsv else {}
    over = load_overrides(overrides)
    out = []
    with open(selection_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            text = r.get("license", "")
            holder, check = "", "n/a"
            if r["lang"] in over:
                text = over[r["lang"]]["license_text"]
                holder = over[r["lang"]].get("copyright_holder", "")
                check = "override: release/license_overrides.csv"
            cls = classify(text)
            if r.get("source") == "ebible" and lic and r["lang"] not in over:
                e = lic.get(r["translation_id"])
                if e is None:
                    check = "not-in-licences.tsv"
                else:
                    holder = e.get("Copyright Holder", "").strip()
                    ecls = classify(_ebible_text(e))
                    if ecls == cls:
                        check = "agrees"
                    else:
                        check = f"differs: licences.tsv says {_ebible_text(e)}"
                        if weights_allowed(cls) and not weights_allowed(ecls):
                            cls = ecls  # stricter wins
            out.append(SourceLicense(
                lang=r["lang"], source=r.get("source", ""), translation_id=r.get("translation_id", ""),
                title=r.get("title", ""), year=r.get("year", ""), license_text=text, license_class=cls,
                copyright_holder=holder, ebible_check=check, release=_release_tier(cls, text),
            ))
    return out


def write_audit(rows: list[SourceLicense], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].as_row()))
        w.writeheader()
        for r in rows:
            w.writerow(r.as_row())


def load_audit(path: str | Path) -> dict[str, dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return {r["lang"]: r for r in csv.DictReader(f)}


# Arms whose training text has one source for every language.
ARM_SOURCES = {
    "un": {
        "source": "United Nations Parallel Corpus v1.0 (Ziemski, Junczys-Dowmunt & Pouliquen, LREC 2016)",
        "license_class": ATTRIBUTION_ONLY,
        "attribution": "Source: United Nations. Ziemski et al. (2016), The United Nations Parallel Corpus v1.0.",
    },
    "opensubs": {
        "source": "OpenSubtitles v2018 via OPUS (Lison & Tiedemann, LREC 2016)",
        "license_class": NO_LICENSE,
        "attribution": "Data from http://www.opensubtitles.org/ via OPUS. Lison & Tiedemann (2016).",
    },
    "synthetic": {
        "source": "Synthetic content-identical corpus (this project; generator chosen by bake-off)",
        "license_class": APACHE_2,
        "attribution": "Generated with an Apache-2.0 open-weight model; see the dataset card.",
    },
    "smoke": {
        "source": "Toy corpus generated by scdg.toy (tests only)",
        "license_class": CC_BY,
        "attribution": "Toy data written by this repository's test code.",
    },
}


# Arm-name prefixes that mean the same source as an ARM_SOURCES key (``os-5mb`` -> OpenSubtitles).
ARM_ALIASES = {"os": "opensubs"}

# Separators between a source language and the variant derived from it: ``tur-cf-fusionalize``,
# ``eng-rq4-engineered``. The derived text inherits the source text's license.
_DERIVED = re.compile(r"-(?:cf|rq4)(?:-|$)")


@lru_cache(maxsize=None)
def _same_text_as() -> dict[str, str]:
    """Bible extras that reuse another language's translation (``uig-latn`` -> ``uig``)."""
    path = ROOT / "data" / "bible" / "extras.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["lang"]: r["same_text_as"] for r in csv.DictReader(f) if r.get("same_text_as")}


def source_lang(lang: str, audit: dict[str, dict] | None = None) -> str:
    """The audit row whose text a run was trained on.

    A counterfactual or RQ4 variant (``<lang>-cf-<variant>``) and a same-text script control
    (``uig-latn``) are rewrites of one sample translation, so they carry its license: a variant of a
    NoDerivatives text stays metrics-only.
    """
    audit = audit or {}
    if lang in audit:
        return lang
    m = _DERIVED.search(lang)
    if m:
        return source_lang(lang[: m.start()], audit)
    return _same_text_as().get(lang, lang)


def arm_source_key(arm: str) -> str:
    key = arm.split("-")[0]
    return ARM_ALIASES.get(key, key)


ARM_SOURCES["os"] = ARM_SOURCES["opensubs"]  # training workflows name OpenSubtitles arms os-*


def run_license(arm: str, lang: str, bible_audit: dict[str, dict] | None = None) -> dict:
    """License decision for one run: class, release tier, weights license and attribution."""
    if arm.startswith(("bible", "counterfactual", "rq4")):
        row = (bible_audit or {}).get(source_lang(lang, bible_audit))
        if row is None:
            cls, src, attr = UNKNOWN, "eBible (translation not in the license audit)", ""
        else:
            cls = row["license_class"]
            src = f"{row['title']} ({row['source']}: {row['translation_id']}), {row['license_text']}"
            holder = f", (c) {row['copyright_holder']}" if row.get("copyright_holder") else ""
            attr = f"Training text: {row['title']}{holder}, {row['license_text']}. Distributed by eBible.org / BibleNLP."
            if row["source"] == "bible-corpus":
                attr = (f"Training text: {row['title']}{holder}, {row['license_text']}, from the "
                        "Christodoulopoulos & Steedman (2015) Bible corpus.")
    else:
        base = ARM_SOURCES.get(arm_source_key(arm))
        if base is None:
            cls, src, attr = UNKNOWN, f"unknown arm {arm!r}", ""
        else:
            cls, src, attr = base["license_class"], base["source"], base["attribution"]
    release = _release_tier(cls, "")
    weights_license = WEIGHTS_LICENSE.get(cls)
    if arm.startswith("bible-ngram"):  # count-based baselines: there is no model file to release
        release, weights_license = "metrics-only", None
    return {
        "license_class": cls,
        "release": release,
        "weights_license": weights_license,
        "source": src,
        "attribution": attr,
    }
