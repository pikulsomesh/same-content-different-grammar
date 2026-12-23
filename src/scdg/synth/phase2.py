"""Phase 2: the conditional synthetic, content-identical corpus (prereg section 6, outcomes of the gate).

Runs only when the gate says so (``scdg.analysis.gates.decide``):

- ``all_pass``          nothing is generated;
- ``only_G2_fails``     about 20 languages, prioritizing verb-final and agglutinative ones;
- ``G1a_or_G3_fails``   the full sample (49 confirmatory languages; Esperanto is RQ4-only and is
                        added because RQ4 uses it, so 50).

Pipeline (each step resumable; outputs under ``runs/synth/corpus/<name>/``):

1. ``plan``      gate outcome -> language list (:func:`select_languages`, a fixed rule)
2. ``seeds``     deterministic seeds (own base seed, so corpus specs never repeat bake-off specs)
3. ``specs``     spec filling by the chosen open model, validation, near-duplicate removal
4. ``realize``   every spec in every language; failed automatic checks are regenerated up to
                 ``max_realize_attempts`` times (new job id per attempt, all attempts kept)
5. ``assemble``  keep specs that pass in *every* language and fit the trainer's byte context, split
                 by a hash of the spec id (independent of which specs survive), and write the trainer's
                 data contract: ``data/processed/synth/<lang>/{train,dev,test}.txt`` + ``*_ids.txt``;
                 test line i is the same spec in every language, as in the Bible arm.

The units are whole documents (one per line, internal line breaks folded to spaces). Train with the
frozen Bible recipe unchanged (``configs/bible.yaml``, arm ``synth``); targets are sized so a language's
training text is about one New Testament (see :data:`CorpusConfig.n_specs`).

Nothing calls an API without ``live=True``. A live corpus run refuses evaluation-only providers
(the NVIDIA free trial forbids distributing generated content) for both spec filling and realization.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import names, prompts
from .bakeoff import Bakeoff, BakeoffConfig
from .checks import check_text
from .concepts import ConceptPool
from .languages import get as get_lang
from .providers import PRESETS, make_provider
from .runner import Budget, Runner, job_id, read_jsonl
from .seeds import Seed, sample_seeds

REPO_ROOT = Path(__file__).resolve().parents[3]

# Providers whose terms allow evaluation only; never used for corpus content.
EVALUATION_ONLY = {k for k, v in PRESETS.items() if k.startswith("nvidia-")}

N_PRIORITY_TARGET = 20
# only_G2_fails: 20 languages in four cells of word order x morphology. 14 of 20 are verb-final or
# agglutinative (the registered priority), and the design stays balanced (10 SOV vs 10 not; 10
# agglutinative vs 10 not) so H1 (SOV vs SVO) and H2 (morphological type) can be replicated at all.
CELL_QUOTAS = {"sov_aggl": 6, "sov_other": 4, "other_aggl": 4, "svo_other": 6}
ALWAYS = ("eng",)          # English: the RQ4 spec-language comparison and the byte-ratio reference
RQ4_ONLY = ("epo",)        # not in the confirmatory H1-H3 models


# --------------------------------------------------------------------------- plan
def _cell(row: dict[str, str]) -> str | None:
    sov = row["word_order"] == "SOV"
    aggl = row["morph_type_prereg"] == "agglutinative"
    if sov:
        return "sov_aggl" if aggl else "sov_other"
    if aggl:
        return "other_aggl"
    return "svo_other" if row["word_order"] == "SVO" else None  # verb-initial / no dominant order: not used


def load_language_table(repo: Path = REPO_ROOT) -> list[dict[str, str]]:
    """features_coded.csv rows, in data/bible/selection.csv order (the registered sample)."""
    with open(repo / "typology" / "data" / "features_coded.csv", encoding="utf-8") as f:
        feats = {r["lang"]: r for r in csv.DictReader(f)}
    with open(repo / "data" / "bible" / "selection.csv", encoding="utf-8") as f:
        order = [r["lang"] for r in csv.DictReader(f)]
    missing = [k for k in order if k not in feats]
    if missing:
        raise ValueError(f"features_coded.csv lacks {missing}")
    return [feats[k] for k in order]


def select_languages(outcome: str, table: list[dict[str, str]] | None = None,
                     exclude: tuple[str, ...] | list[str] = ()) -> dict[str, Any]:
    """The fixed language rule for each gate outcome.

    ``exclude``: languages the bake-off found the generator cannot write (selection rule in
    ``bakeoff.select``); each is replaced by the next language of its cell.

    only_G2_fails rule: fill each cell's quota in turn (cells in :data:`CELL_QUOTAS` order),
    always taking the candidate whose language family has the fewest picks so far across all
    cells, ties broken by the order of data/bible/selection.csv. English is always included
    and counts against the svo_other quota.
    """
    table = table if table is not None else load_language_table()
    excl = set(exclude)
    if outcome == "all_pass":
        return {"outcome": outcome, "languages": [], "rule": "no generation"}
    if outcome == "G1a_or_G3_fails":
        langs = [r["lang"] for r in table if r["lang"] not in excl]
        return {"outcome": outcome, "languages": langs, "excluded": sorted(excl),
                "rule": "full registered sample (Esperanto for RQ4 only)"}
    if outcome != "only_G2_fails":
        raise ValueError(f"gate outcome {outcome!r} cannot be planned (incomplete gate?)")

    by_lang = {r["lang"]: r for r in table}
    fam_count: Counter[str] = Counter()
    picks: dict[str, list[str]] = {c: [] for c in CELL_QUOTAS}
    for k in ALWAYS:
        c = _cell(by_lang[k])
        picks[c].append(k)
        fam_count[by_lang[k]["glottolog_family"]] += 1
    shortfall = {}
    for cell, quota in CELL_QUOTAS.items():
        pool = [r for r in table if _cell(r) == cell and r["lang"] not in excl
                and r["lang"] not in RQ4_ONLY and r["lang"] not in picks[cell]]
        while len(picks[cell]) < quota and pool:
            best = min(range(len(pool)), key=lambda i: (fam_count[pool[i]["glottolog_family"]], i))
            r = pool.pop(best)
            picks[cell].append(r["lang"])
            fam_count[r["glottolog_family"]] += 1
        if len(picks[cell]) < quota:
            shortfall[cell] = quota - len(picks[cell])
    order = {r["lang"]: i for i, r in enumerate(table)}
    langs = sorted((k for ks in picks.values() for k in ks), key=order.__getitem__)
    return {"outcome": outcome, "languages": langs, "cells": picks, "excluded": sorted(excl),
            "shortfall": shortfall, "families": dict(fam_count),
            "rule": "4 cells (word order x morphology), quotas " + json.dumps(CELL_QUOTAS)
                    + "; family-balanced greedy fill in selection.csv order; English always in"}


def outcome_from_gate_file(path: Path | str) -> str:
    """Read the gate decision written by the analysis (``gates.json`` or a report JSON with ``decision``)."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    d = d.get("gates", d)
    return d["decision"]["outcome"] if "decision" in d else d["outcome"]


# --------------------------------------------------------------------------- corpus
@dataclass
class CorpusConfig:
    name: str = "phase2"
    outcome: str = "only_G2_fails"
    languages: list[str] = field(default_factory=list)   # empty: from the plan
    exclude: list[str] = field(default_factory=list)      # bake-off exclusions
    # ~1,500 seeds -> ~1,250 kept documents of ~10 sentences: about one New Testament of training
    # text per language (English ~170k words), and a test set (~125 documents, ~17k words) the size
    # of the Bible test books.
    n_specs: int = 1500
    base_seed: int = 20270101          # not the bake-off's 20261220: no corpus spec repeats a bake-off spec
    max_sentences: int = 12            # Bible verses are short; long documents would hit the byte context
    spec_filler: str = "local-gemma-4-26b-a4b"
    generator: str = "local-gemma-4-26b-a4b"
    max_spec_attempts: int = 3
    max_realize_attempts: int = 3
    dedup_threshold: float = 0.8
    budget_usd: float = 60.0           # hard cap per runner invocation (local providers cost $0)
    workers: int = 4
    names_mode: str = "fixed"
    glotlid_model: str | None = None
    byte_premiums: dict[str, float] = field(default_factory=dict)  # empty: features_coded.csv
    # Length sanity check against the English realization of the same spec: catches truncated or padded
    # texts. Wide on purpose (FLORES premiums are only a guide for generated text). A failing spec is
    # regenerated, then dropped from every language, so the corpus stays content-identical.
    byte_ratio_check: bool = True
    sentence_check: bool = True             # sentence count within ±50% of the spec's length target
    premium_tolerance: float = 2.0
    split: dict[str, float] = field(default_factory=lambda: {"test": 0.10, "dev": 0.05})
    max_unit_bytes: int = 6000         # trainer byte context is 6,144 incl. 2 separators; keep a margin
    out_root: str = "data/processed/synth"

    @classmethod
    def load(cls, path: Path | str) -> CorpusConfig:
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    @property
    def dir(self) -> Path:
        return REPO_ROOT / "runs" / "synth" / "corpus" / self.name


def split_of(spec_id: str, split: dict[str, float]) -> str:
    """test / dev / train from a hash of the spec id alone (stable whichever specs survive)."""
    u = int(hashlib.sha256(f"scdg-synth-split|{spec_id}".encode()).hexdigest()[:12], 16) / 16**12
    if u < split["test"]:
        return "test"
    if u < split["test"] + split["dev"]:
        return "dev"
    return "train"


_WS = re.compile(r"\s+")


def one_line(text: str) -> str:
    """A document as one training unit: every run of whitespace (line breaks too) becomes one space."""
    return _WS.sub(" ", text).strip()


class Corpus(Bakeoff):
    """The full corpus, reusing the bake-off's seed, spec and check machinery with one generator."""

    def __init__(self, cfg: CorpusConfig, pool: ConceptPool | None = None, root: Path | None = None,
                 repo: Path = REPO_ROOT, log=print):
        self.ccfg = cfg
        self.repo = repo
        langs = cfg.languages or select_languages(cfg.outcome, load_language_table(repo), cfg.exclude)["languages"]
        if not langs:
            raise ValueError(f"gate outcome {cfg.outcome!r}: no synthetic corpus is generated")
        premiums = cfg.byte_premiums or {r["lang"]: float(r["byte_premium"]) for r in load_language_table(repo)}
        bcfg = BakeoffConfig(name=cfg.name, n_specs=cfg.n_specs, base_seed=cfg.base_seed, languages=langs,
                             spec_filler=cfg.spec_filler, candidates=[cfg.generator], extractor="mock",
                             max_spec_attempts=cfg.max_spec_attempts, dedup_threshold=cfg.dedup_threshold,
                             budget_usd_per_candidate=cfg.budget_usd, workers=cfg.workers,
                             names_mode=cfg.names_mode, glotlid_model=cfg.glotlid_model,
                             byte_premiums=premiums)
        super().__init__(bcfg, pool=pool, root=root or cfg.dir, log=log)

    def _guard(self, live: bool) -> None:
        if not live:
            return
        bad = {self.ccfg.spec_filler, self.ccfg.generator} & EVALUATION_ONLY
        if bad:
            raise PermissionError(f"{sorted(bad)}: evaluation-only terms; corpus content cannot come from them")

    def seeds(self) -> list[Seed]:
        p = self.dir / "seeds.jsonl"
        ss = sample_seeds(self.pool, self.cfg.n_specs, base_seed=self.cfg.base_seed,
                          max_sentences=self.ccfg.max_sentences)
        with open(p, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(s.to_dict()) + "\n" for s in ss)
        return ss

    def specs(self, live: bool = False) -> dict[str, Any]:
        self._guard(live)
        return super().specs(live)

    # ------------------------------------------------------------- realize with regeneration
    @property
    def realize_path(self) -> Path:
        return self.dir / "realize.jsonl"

    def _check_row(self, r: dict[str, Any], spec: dict[str, Any], eng_bytes: dict[str, int]):
        m = r["meta"]
        return check_text(r["text"], get_lang(m["lang"]), spec["length"]["sentences"],
                          glotlid_model=self.cfg.glotlid_model,
                          english_bytes=eng_bytes.get(m["spec_id"]) if m["lang"] != "eng" else None,
                          byte_premium=self.cfg.byte_premiums.get(m["lang"]) if self.ccfg.byte_ratio_check else None,
                          premium_tolerance=self.ccfg.premium_tolerance,
                          check_sentences=self.ccfg.sentence_check)

    def status(self) -> dict[tuple[str, str], dict[str, Any]]:
        """(lang, spec_id) -> {"attempts", "passed": row or None, "problems"}; first passing attempt wins."""
        specs = {s["id"]: s for s in self._load_specs()}
        rows = [r for r in read_jsonl(self.realize_path) if r.get("status") == "ok"]
        rows.sort(key=lambda r: r["meta"].get("attempt", 0))
        # English byte reference: the first passing English realization, else the first English one.
        eng: dict[str, int] = {}
        for r in rows:
            if r["meta"]["lang"] == "eng":
                eng.setdefault(r["meta"]["spec_id"], len(r["text"].encode()))
        st: dict[tuple[str, str], dict[str, Any]] = {
            (lk, sid): {"attempts": 0, "passed": None, "problems": []} for lk in self.cfg.languages for sid in specs}
        for r in rows:
            k = (r["meta"]["lang"], r["meta"]["spec_id"])
            if k not in st:
                continue
            st[k]["attempts"] += 1
            if st[k]["passed"] is not None:
                continue
            res = self._check_row(r, specs[k[1]], eng)
            if res.passed:
                st[k]["passed"] = r
            else:
                st[k]["problems"].extend(res.problems)
        return st

    def realize(self, live: bool = False, limit: int | None = None) -> dict[str, Any]:  # type: ignore[override]
        self._guard(live)
        specs = self._load_specs()[:limit] if limit else self._load_specs()
        provider = make_provider(self.ccfg.generator, live)
        langs = sorted(self.cfg.languages, key=lambda k: k != "eng")  # English first: byte reference
        for _ in range(self.ccfg.max_realize_attempts):
            st = self.status()
            jobs = []
            for lk in langs:
                lang = get_lang(lk)
                for s in specs:
                    cur = st[(lk, s["id"])]
                    if cur["passed"] is not None or cur["attempts"] >= self.ccfg.max_realize_attempts:
                        continue
                    a = cur["attempts"]
                    mapping = names.assign(s, lk) if self.cfg.names_mode == "fixed" else None
                    jobs.append({
                        "job_id": job_id("corpus_realize", self.ccfg.generator, lk, s["id"], a),
                        "stage": "realize", "prompt_id": prompts.REALIZE_ID,
                        "messages": prompts.realize_messages(s, lang, self.pool, names=mapping),
                        "meta": {"lang": lk, "spec_id": s["id"], "candidate": self.ccfg.generator,
                                 "script": lang.script, "sentences": s["length"]["sentences"],
                                 "names": mapping, "attempt": a,
                                 "names_mode": "fixed" if mapping is not None else "localized"},
                    })
            if not jobs:
                break
            stats = Runner(provider, self.realize_path, live=live, workers=self.cfg.workers,
                           budget=Budget(max_cost_usd=self.ccfg.budget_usd), log=self.log).run(jobs)
            if stats.stopped_reason:
                self.log(f"realize stopped: {stats.stopped_reason}")
                break
        return self.summary()

    def summary(self) -> dict[str, Any]:
        st = self.status()
        per = defaultdict(lambda: {"passed": 0, "failed": 0, "attempts": 0})
        for (lk, _), v in st.items():
            per[lk]["passed" if v["passed"] is not None else "failed"] += 1
            per[lk]["attempts"] += v["attempts"]
        rows = read_jsonl(self.realize_path)
        out = {"languages": dict(per),
               "tokens_out": sum(r.get("tokens_out", 0) for r in rows),
               "tokens_in": sum(r.get("tokens_in", 0) for r in rows),
               "cost_usd": round(sum(r.get("cost_usd", 0.0) for r in rows), 4)}
        (self.dir / "realize_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        return out

    # ------------------------------------------------------------- assemble
    def assemble(self, out_root: Path | None = None) -> dict[str, Any]:
        out_root = out_root or (self.repo / self.ccfg.out_root)
        st = self.status()
        specs = self._load_specs()
        langs = list(self.cfg.languages)
        kept, dropped = [], Counter()
        for s in specs:
            rows = [st[(lk, s["id"])]["passed"] for lk in langs]
            if any(r is None for r in rows):
                dropped["failed_in_some_language"] += 1
                continue
            texts = {lk: one_line(r["text"]) for lk, r in zip(langs, rows)}
            if any(not t for t in texts.values()):
                dropped["empty"] += 1
                continue
            if max(len(t.encode()) for t in texts.values()) > self.ccfg.max_unit_bytes:
                dropped["over_byte_context"] += 1
                continue
            kept.append((s["id"], texts, {lk: r["job_id"] for lk, r in zip(langs, rows)}))
        splits: dict[str, list] = {"train": [], "dev": [], "test": []}
        for item in kept:
            splits[split_of(item[0], self.ccfg.split)].append(item)
        manifest: dict[str, Any] = {
            "arm": "synth", "name": self.ccfg.name, "outcome": self.ccfg.outcome, "languages": langs,
            "generator": self.ccfg.generator, "generator_model": PRESETS[self.ccfg.generator].model
            if self.ccfg.generator in PRESETS else self.ccfg.generator,
            "spec_filler": self.ccfg.spec_filler, "prompt_ids": {"realize": prompts.REALIZE_ID,
                                                                  "spec_fill": prompts.SPEC_FILL_ID},
            "config": asdict(self.ccfg), "specs": len(specs), "kept": len(kept), "dropped": dict(dropped),
            "units": {k: len(v) for k, v in splits.items()}, "sha256": {},
        }
        for lk in langs:
            d = out_root / lk
            d.mkdir(parents=True, exist_ok=True)
            for name, items in splits.items():
                body = "".join(t[lk] + "\n" for _, t, _ in items)
                (d / f"{name}.txt").write_text(body, encoding="utf-8", newline="\n")
                (d / f"{name}_ids.txt").write_text("".join(i + "\n" for i, _, _ in items), encoding="utf-8",
                                                   newline="\n")
                manifest["sha256"].setdefault(lk, {})[name] = hashlib.sha256(body.encode()).hexdigest()
            (d / "provenance.tsv").write_text(
                "spec_id\tsplit\trealize_job\n" + "".join(
                    f"{i}\t{split_of(i, self.ccfg.split)}\t{j[lk]}\n" for i, _, j in kept), encoding="utf-8")
        (out_root / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        self.log(f"assembled {len(kept)}/{len(specs)} specs x {len(langs)} languages -> {out_root} "
                 f"(train {manifest['units']['train']}, dev {manifest['units']['dev']}, "
                 f"test {manifest['units']['test']}; dropped {dict(dropped)})")
        return manifest


# --------------------------------------------------------------------------- estimate
@dataclass
class EstimateAssumptions:
    """Every number the cost estimate rests on. Replace the token guesses with bake-off measurements
    (:func:`calibrate` reads them from realization rows) before committing money."""
    eng_tokens_per_sentence: float = 22.0     # Gemma-family tokenizer, plain narrative English
    premium_exponent: float = 0.8             # tokens scale with UTF-8 byte premium ** this (big vocab)
    realize_prompt_tokens: float = 1600.0     # instruction + spec JSON + concept glossary
    spec_fill_in: float = 2500.0
    spec_fill_out: float = 900.0
    spec_valid_rate: float = 0.85             # valid and not a near-duplicate after up to 3 attempts
    regen_overhead: float = 0.20              # extra realizations from failed checks
    # Claude QA sample (judge + round-trip extraction), Message Batches = 50% of list price
    qa_docs_per_language: int = 20
    qa_in_tokens: float = 2500.0
    qa_out_tokens: float = 1500.0             # includes adaptive thinking
    qa_model: str = "claude-opus-5-5"
    qa_price_in: float = 4.0                  # USD / M tokens, list (checked 2026-12-21)
    qa_price_out: float = 20.0
    batch_discount: float = 0.5
    # Mac Mini self-hosting
    mac_watts: float = 45.0
    usd_per_kwh: float = 0.20


def _mean_sentences(n: int = 4000, max_sentences: int = 12) -> float:
    import random
    rng = random.Random(0)
    tot = 0
    for _ in range(n):
        e = rng.randint(2, 6)
        tot += max(6, min(max_sentences, 3 * e + rng.randint(-1, 2)))
    return tot / n


def calibrate(rows: list[dict[str, Any]], specs: dict[str, dict[str, Any]] | None = None) -> dict[str, float]:
    """Measured output tokens per sentence per language from realization rows (bake-off or corpus)."""
    acc: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r.get("status") != "ok" or not r.get("tokens_out"):
            continue
        m = r["meta"]
        n = m.get("sentences") or (specs or {}).get(m["spec_id"], {}).get("length", {}).get("sentences")
        if n:
            acc[m["lang"]].append(r["tokens_out"] / n)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def estimate(cfg: CorpusConfig | None = None, a: EstimateAssumptions | None = None,
             languages: list[str] | None = None, tokens_per_sentence: dict[str, float] | None = None,
             mac_tokens_per_s: tuple[float, ...] = (40.0, 120.0, 400.0),
             table: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Tokens, dollars and Mac Mini days for one corpus configuration."""
    cfg = cfg or CorpusConfig()
    a = a or EstimateAssumptions()
    table = table or load_language_table()
    prem = {r["lang"]: float(r["byte_premium"]) for r in table}
    langs = languages or cfg.languages or select_languages(cfg.outcome, table, cfg.exclude)["languages"]
    sents = _mean_sentences(max_sentences=cfg.max_sentences)
    n_kept = cfg.n_specs * a.spec_valid_rate
    tps = {k: (tokens_per_sentence or {}).get(k, a.eng_tokens_per_sentence * prem[k] ** a.premium_exponent)
           for k in langs}
    out_tok = {k: n_kept * sents * tps[k] * (1 + a.regen_overhead) for k in langs}
    in_tok = {k: n_kept * a.realize_prompt_tokens * (1 + a.regen_overhead) for k in langs}
    spec_in, spec_out = cfg.n_specs * a.spec_fill_in * 1.3, cfg.n_specs * a.spec_fill_out * 1.3
    T_out = sum(out_tok.values()) + spec_out
    T_in = sum(in_tok.values()) + spec_in
    providers = {}
    for p in ("bedrock-gemma-4-26b-a4b", "bedrock-gemma-4-31b"):
        c = PRESETS[p]
        providers[p] = {"usd": round(c.cost(int(T_in), int(T_out)), 2)}
    mac = {}
    for r in mac_tokens_per_s:
        # prompt processing on Apple silicon is ~10x faster than decoding; count it at that rate
        hours = (T_out / r + T_in / (10 * r)) / 3600
        mac[f"{int(r)} tok/s"] = {"days": round(hours / 24, 1),
                                  "electricity_usd": round(hours * a.mac_watts / 1000 * a.usd_per_kwh, 2)}
    qa_docs = a.qa_docs_per_language * len(langs)
    qa_usd = 2 * qa_docs * (a.qa_in_tokens * a.qa_price_in + a.qa_out_tokens * a.qa_price_out) / 1e6 * a.batch_discount
    words_eng = n_kept * sents * a.eng_tokens_per_sentence / 1.3
    return {
        "languages": langs, "n_languages": len(langs), "n_specs": cfg.n_specs, "expected_kept_specs": round(n_kept),
        "mean_sentences_per_doc": round(sents, 2), "english_words_per_language": round(words_eng),
        "output_tokens": round(T_out), "input_tokens": round(T_in),
        "output_tokens_per_language": {k: round(v) for k, v in out_tok.items()},
        "providers": providers, "mac_mini": mac,
        "claude_qa": {"docs": qa_docs, "model": a.qa_model, "usd": round(qa_usd, 2)},
        "assumptions": asdict(a),
    }


def estimate_table(outcomes=("only_G2_fails", "G1a_or_G3_fails"), n_specs=(1500, 3000, 15000),
                   **kw) -> list[dict[str, Any]]:
    rows = []
    for o in outcomes:
        for n in n_specs:
            e = estimate(CorpusConfig(outcome=o, n_specs=n), **kw)
            rows.append({"outcome": o, "n_specs": n, "n_languages": e["n_languages"],
                         "eng_words_per_lang": e["english_words_per_language"],
                         "output_Mtok": round(e["output_tokens"] / 1e6, 1),
                         "input_Mtok": round(e["input_tokens"] / 1e6, 1),
                         **{f"{p}_usd": v["usd"] for p, v in e["providers"].items()},
                         **{f"mac_{k.replace(' ', '')}_days": v["days"] for k, v in e["mac_mini"].items()},
                         "claude_qa_usd": e["claude_qa"]["usd"]})
    return rows


def markdown_table(rows: list[dict[str, Any]]) -> str:
    cols = list(rows[0])
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(f"{r[c]:,}" if isinstance(r[c], (int, float)) and not isinstance(r[c], bool)
                              else str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(out)


__all__ = [
    "CELL_QUOTAS",
    "EVALUATION_ONLY",
    "Corpus",
    "CorpusConfig",
    "EstimateAssumptions",
    "calibrate",
    "estimate",
    "estimate_table",
    "load_language_table",
    "markdown_table",
    "one_line",
    "outcome_from_gate_file",
    "select_languages",
    "split_of",
]
