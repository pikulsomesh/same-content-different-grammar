"""The generator bake-off (brief section 8b).

Pipeline, each step resumable and writing under ``runs/synth/bakeoff/<name>/``:

1. ``seeds``    sample N seeds (deterministic)
2. ``specs``    the spec filler (an open model, never Claude: specs become corpus
                content) turns seeds into specs; validate, retry invalid ones,
                drop near-duplicates. One spec set is shared by all candidates.
3. ``realize``  each candidate writes every spec in every bake-off language
4. ``check``    script, language ID, length and leakage checks
5. ``extract``  round-trip extraction (a judge reads the text back into a spec)
6. ``judge``    Claude scores fluency, faithfulness and naturalness (batch file)
7. ``report``   per candidate x language table and the selection rule
"""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import anthropic_batch, names, prompts
from .checks import check_text
from .concepts import ConceptPool
from .dedup import deduplicate
from .languages import BAKEOFF_LANGUAGES
from .languages import get as get_lang
from .providers import make_provider
from .roundtrip import compare
from .runner import Budget, Runner, job_id, read_jsonl
from .seeds import Seed, sample_seeds
from .spec import extract_json, validate_spec

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass
class BakeoffConfig:
    name: str = "dec2026"
    n_specs: int = 50
    base_seed: int = 20261220
    languages: list[str] = field(default_factory=lambda: list(BAKEOFF_LANGUAGES))
    spec_filler: str = "nvidia-gemma-4-31b"
    candidates: list[str] = field(default_factory=lambda: ["nvidia-gemma-4-31b", "nvidia-qwen3.5-122b"])
    extractor: str = "anthropic-batch"
    judge_model: str = anthropic_batch.DEFAULT_JUDGE_MODEL
    max_spec_attempts: int = 3
    dedup_threshold: float = 0.8
    budget_usd_per_candidate: float = 5.0
    workers: int = 4
    names_mode: str = "fixed"  # "fixed" (data/synth/names lists, mapping recorded) or "localized" (generator picks)
    glotlid_model: str | None = None
    byte_premiums: dict[str, float] = field(default_factory=dict)
    selection: dict[str, Any] = field(default_factory=lambda: {
        "min_langid_ok": 0.9, "min_check_pass": 0.8, "tie_margin": 0.1})

    @classmethod
    def load(cls, path: Path | str) -> BakeoffConfig:
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    @property
    def dir(self) -> Path:
        return REPO_ROOT / "runs" / "synth" / "bakeoff" / self.name


class Bakeoff:
    def __init__(self, cfg: BakeoffConfig, pool: ConceptPool | None = None, root: Path | None = None,
                 log=print):
        self.cfg = cfg
        self.pool = pool or ConceptPool.load()
        self.dir = root or cfg.dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.log = log

    # ---------------------------------------------------------------- 1 seeds
    def seeds(self) -> list[Seed]:
        p = self.dir / "seeds.jsonl"
        ss = sample_seeds(self.pool, self.cfg.n_specs, base_seed=self.cfg.base_seed)
        with open(p, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(s.to_dict()) + "\n" for s in ss)
        return ss

    def _load_seeds(self) -> list[Seed]:
        p = self.dir / "seeds.jsonl"
        return [Seed(**r) for r in read_jsonl(p)] if p.exists() else self.seeds()

    # ---------------------------------------------------------------- 2 specs
    def specs(self, live: bool = False) -> dict[str, Any]:
        raw = self.dir / "specs_raw.jsonl"
        seeds = self._load_seeds()
        for _ in range(self.cfg.max_spec_attempts):
            status = self._spec_status(seeds, raw)
            todo = [s for s in seeds if status[s.seed_id]["valid"] is None
                    and status[s.seed_id]["attempts"] < self.cfg.max_spec_attempts]
            if not todo:
                break
            jobs = [{
                "job_id": job_id("spec_fill", self.cfg.spec_filler, s.seed_id, status[s.seed_id]["attempts"]),
                "stage": "spec_fill", "prompt_id": prompts.SPEC_FILL_ID,
                "messages": prompts.spec_fill_messages(s, self.pool),
                "meta": {"seed": s.to_dict(), "seed_id": s.seed_id, "attempt": status[s.seed_id]["attempts"]},
            } for s in todo]
            Runner(make_provider(self.cfg.spec_filler, live), raw, live=live, workers=self.cfg.workers,
                   budget=Budget(max_cost_usd=self.cfg.budget_usd_per_candidate), log=self.log).run(jobs)
        status = self._spec_status(seeds, raw)
        valid = [status[s.seed_id]["valid"] for s in seeds if status[s.seed_id]["valid"] is not None]
        kept, dups = deduplicate(valid, self.cfg.dedup_threshold)
        with open(self.dir / "specs.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in kept)
        summary = {"seeds": len(seeds), "valid": len(valid), "near_duplicates": len(dups), "kept": len(kept),
                   "invalid_seeds": {k: v["errors"][:3] for k, v in status.items() if v["valid"] is None}}
        (self.dir / "specs_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        self.log(f"specs: {summary['valid']}/{summary['seeds']} valid, {summary['kept']} kept after dedup")
        return summary

    def _spec_status(self, seeds: list[Seed], raw: Path) -> dict[str, dict[str, Any]]:
        st = {s.seed_id: {"valid": None, "attempts": 0, "errors": []} for s in seeds}
        by_seed = {s.seed_id: s for s in seeds}
        for r in read_jsonl(raw):
            sid = r.get("meta", {}).get("seed_id")
            if sid not in st or r.get("status") != "ok":
                continue
            st[sid]["attempts"] += 1
            if st[sid]["valid"] is not None:
                continue
            try:
                spec = extract_json(r["text"])
            except ValueError as e:
                st[sid]["errors"].append(f"json: {e}")
                continue
            if isinstance(spec, dict):  # the filler must keep the seed's ids
                spec["id"], spec["seed_id"] = by_seed[sid].doc_id, sid
            errs = validate_spec(spec, self.pool)
            if errs:
                st[sid]["errors"].extend(errs)
            else:
                st[sid]["valid"] = spec
        return st

    def _load_specs(self) -> list[dict[str, Any]]:
        return read_jsonl(self.dir / "specs.jsonl")

    # ---------------------------------------------------------------- 3 realize
    def realize(self, candidate: str, live: bool = False, limit: int | None = None) -> None:
        specs = self._load_specs()[:limit] if limit else self._load_specs()
        jobs = []
        missing_names: set[str] = set()
        for lk in self.cfg.languages:
            lang = get_lang(lk)
            for s in specs:
                mapping = names.assign(s, lk) if self.cfg.names_mode == "fixed" else None
                if self.cfg.names_mode == "fixed" and mapping is None:
                    missing_names.add(lk)
                jobs.append({
                    "job_id": job_id("realize", candidate, lk, s["id"], json.dumps(mapping, sort_keys=True)),
                    "stage": "realize", "prompt_id": prompts.REALIZE_ID,
                    "messages": prompts.realize_messages(s, lang, self.pool, names=mapping),
                    "meta": {"lang": lk, "spec_id": s["id"], "candidate": candidate, "script": lang.script,
                             "sentences": s["length"]["sentences"], "names": mapping,
                             "names_mode": "fixed" if mapping is not None else "localized"},
                })
        if missing_names:
            self.log(f"WARNING: no name list for {sorted(missing_names)}; the generator picks names there "
                     "(run build-name-lists). Recorded as names_mode=localized.")
        Runner(make_provider(candidate, live), self.dir / f"realize_{candidate}.jsonl", live=live,
               workers=self.cfg.workers, budget=Budget(max_cost_usd=self.cfg.budget_usd_per_candidate),
               log=self.log).run(jobs)

    def _realizations(self) -> dict[str, list[dict[str, Any]]]:
        out = {}
        for c in self.cfg.candidates:
            rows = [r for r in read_jsonl(self.dir / f"realize_{c}.jsonl") if r.get("status") == "ok"]
            if rows:
                out[c] = rows
        return out

    # ---------------------------------------------------------------- 4 check
    def check(self) -> None:
        specs = {s["id"]: s for s in self._load_specs()}
        for cand, rows in self._realizations().items():
            eng = {r["meta"]["spec_id"]: len(r["text"].encode()) for r in rows if r["meta"]["lang"] == "eng"}
            with open(self.dir / f"checks_{cand}.jsonl", "w", encoding="utf-8") as f:
                for r in rows:
                    m = r["meta"]
                    lang = get_lang(m["lang"])
                    res = check_text(r["text"], lang, specs[m["spec_id"]]["length"]["sentences"],
                                     glotlid_model=self.cfg.glotlid_model,
                                     english_bytes=eng.get(m["spec_id"]) if m["lang"] != "eng" else None,
                                     byte_premium=self.cfg.byte_premiums.get(m["lang"]))
                    f.write(json.dumps({"job_id": r["job_id"], "candidate": cand, "lang": m["lang"],
                                        "spec_id": m["spec_id"], **res.as_dict()}, ensure_ascii=False) + "\n")

    # ---------------------------------------------------------------- 5/6 extract + judge jobs
    def _judge_jobs(self, stage: str) -> list[dict[str, Any]]:
        specs = {s["id"]: s for s in self._load_specs()}
        jobs = []
        for rows in self._realizations().values():
            for r in rows:
                m = r["meta"]
                lang, spec = get_lang(m["lang"]), specs[m["spec_id"]]
                if stage == "roundtrip_extract":
                    msgs, pid = prompts.extract_messages(r["text"], lang, spec, self.pool), prompts.EXTRACT_ID
                else:
                    msgs, pid = prompts.judge_messages(r["text"], lang, spec, self.pool), prompts.JUDGE_ID
                jobs.append({"job_id": job_id(stage, r["job_id"]), "stage": stage, "prompt_id": pid,
                             "messages": msgs, "meta": {**m, "realize_job": r["job_id"], "spec": spec}})
        return jobs

    def extract(self, live: bool = False) -> None:
        """Round-trip extraction with an OpenAI-compatible extractor (use export_batch for Claude)."""
        if self.cfg.extractor == "anthropic-batch":
            raise ValueError("extractor is anthropic-batch: use export-batch / ingest-batch")
        Runner(make_provider(self.cfg.extractor, live), self.dir / "extract.jsonl", live=live,
               workers=self.cfg.workers, log=self.log).run(self._judge_jobs("roundtrip_extract"))

    def export_batch(self, stage: str) -> Path:
        jobs = self._judge_jobs(stage)
        for j in jobs:  # the spec is in the prompt already; keep the sidecar small
            j["meta"] = {k: v for k, v in j["meta"].items() if k != "spec"}
        p = self.dir / f"batch_{stage}.jsonl"
        n = anthropic_batch.write_batch(jobs, p, model=self.cfg.judge_model)
        self.log(f"wrote {n} {stage} requests for {self.cfg.judge_model} -> {p}")
        return p

    def ingest_batch(self, stage: str, results: Path | str) -> int:
        rows = anthropic_batch.ingest_results(results, self.dir / f"batch_{stage}.jobs.jsonl")
        out = self.dir / ("extract.jsonl" if stage == "roundtrip_extract" else "judge.jsonl")
        with open(out, "a", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        return len(rows)

    def judge_with(self, provider: str, live: bool = False) -> None:
        """Judge with any provider preset (mock for dry runs)."""
        Runner(make_provider(provider, live), self.dir / "judge.jsonl", live=live,
               workers=self.cfg.workers, log=self.log).run(self._judge_jobs("judge"))

    # ---------------------------------------------------------------- 7 report
    def report(self) -> dict[str, Any]:
        specs = {s["id"]: s for s in self._load_specs()}
        cells: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        tok: dict[tuple[str, str], list[float]] = defaultdict(list)
        for cand, rows in self._realizations().items():
            for r in rows:
                k = (cand, r["meta"]["lang"])
                cells[k]["n"].append(1)
                tok[k].append(r.get("tokens_out", 0))
                cells[k]["cost"].append(r.get("cost_usd", 0.0))
            for c in read_jsonl(self.dir / f"checks_{cand}.jsonl"):
                k = (cand, c["lang"])
                cells[k]["check_pass"].append(float(c["passed"]))
                cells[k]["script_ok"].append(float(c["script_ok"]))
                cells[k]["leak"].append(float(bool(c["leaks"])))
                if c.get("langid_ok") is not None:
                    cells[k]["langid_ok"].append(float(c["langid_ok"]))
        for r in read_jsonl(self.dir / "extract.jsonl"):
            if r.get("status") != "ok":
                continue
            m = r["meta"]
            k = (m["candidate"], m["lang"])
            try:
                ext = extract_json(r["text"])
                cells[k]["roundtrip"].append(compare(specs[m["spec_id"]], ext)["overall"])
            except (ValueError, KeyError, TypeError, AttributeError):
                cells[k]["roundtrip"].append(0.0)
        for r in read_jsonl(self.dir / "judge.jsonl"):
            if r.get("status") != "ok":
                continue
            m = r["meta"]
            k = (m["candidate"], m["lang"])
            try:
                j = extract_json(r["text"])
                for f in ("fluency", "faithfulness", "naturalness"):
                    cells[k][f].append(float(j[f]))
            except (ValueError, KeyError, TypeError):
                continue

        def mean(xs):
            return round(statistics.fmean(xs), 4) if xs else None

        table = []
        for (cand, lang), d in sorted(cells.items()):
            row = {"candidate": cand, "lang": lang, "n": len(d["n"]),
                   "mean_tokens_out": mean(tok[(cand, lang)]), "cost_usd": round(sum(d["cost"]), 4)}
            for f in ("check_pass", "script_ok", "langid_ok", "leak", "roundtrip",
                      "fluency", "faithfulness", "naturalness"):
                row[f] = mean(d[f])
            row["quality"] = (round((row["fluency"] + row["faithfulness"]) / 2, 4)
                              if row["fluency"] is not None and row["faithfulness"] is not None else None)
            table.append(row)
        decision = select(table, self.cfg.languages, self.cfg.selection)
        with open(self.dir / "report.csv", "w", encoding="utf-8", newline="") as f:
            if table:
                w = csv.DictWriter(f, fieldnames=list(table[0]))
                w.writeheader()
                w.writerows(table)
        (self.dir / "report.md").write_text(_markdown(table, decision, self.cfg), encoding="utf-8")
        (self.dir / "decision.json").write_text(json.dumps(decision, indent=1), encoding="utf-8")
        return {"table": table, "decision": decision}


def select(table: list[dict[str, Any]], languages: list[str], rule: dict[str, Any]) -> dict[str, Any]:
    """Selection rule (propose for pre-registration before the bake-off is run live).

    A candidate is eligible if, in every bake-off language, language ID passes on
    at least ``min_langid_ok`` of documents (script check if no GlotLID model) and
    all automatic checks pass on at least ``min_check_pass``. Eligible candidates
    are ranked by mean judge quality ((fluency + faithfulness) / 2) over
    languages. Candidates within ``tie_margin`` of the best are then ranked by
    their worst language, then by mean round-trip score.
    """
    by = defaultdict(dict)
    for r in table:
        by[r["candidate"]][r["lang"]] = r
    summary = {}
    for cand, langs in by.items():
        missing = [l for l in languages if l not in langs]
        lid = [(langs[l]["langid_ok"] if langs[l]["langid_ok"] is not None else langs[l]["script_ok"]) or 0.0
               for l in languages if l in langs]
        chk = [langs[l]["check_pass"] or 0.0 for l in languages if l in langs]
        q = [langs[l]["quality"] for l in languages if l in langs and langs[l]["quality"] is not None]
        rt = [langs[l]["roundtrip"] for l in languages if l in langs and langs[l]["roundtrip"] is not None]
        reasons = []
        if missing:
            reasons.append(f"missing languages {missing}")
        if lid and min(lid) < rule["min_langid_ok"]:
            reasons.append(f"language ID {min(lid):.2f} < {rule['min_langid_ok']}")
        if chk and min(chk) < rule["min_check_pass"]:
            reasons.append(f"check pass {min(chk):.2f} < {rule['min_check_pass']}")
        if len(q) < len(languages):
            reasons.append("judge scores incomplete")
        summary[cand] = {"eligible": not reasons, "reasons": reasons,
                         "mean_quality": round(statistics.fmean(q), 4) if q else None,
                         "worst_quality": min(q) if q else None,
                         "mean_roundtrip": round(statistics.fmean(rt), 4) if rt else None}
    elig = [c for c, s in summary.items() if s["eligible"]]
    winner = None
    if elig:
        best = max(summary[c]["mean_quality"] for c in elig)
        close = [c for c in elig if summary[c]["mean_quality"] >= best - rule["tie_margin"]]
        close.sort(key=lambda c: (summary[c]["worst_quality"], summary[c]["mean_roundtrip"] or 0.0,
                                  summary[c]["mean_quality"]), reverse=True)
        winner = close[0]
    return {"rule": rule, "candidates": summary, "winner": winner}


def _markdown(table: list[dict[str, Any]], decision: dict[str, Any], cfg: BakeoffConfig) -> str:
    cols = ["candidate", "lang", "n", "check_pass", "script_ok", "langid_ok", "leak", "roundtrip",
            "fluency", "faithfulness", "naturalness", "mean_tokens_out", "cost_usd"]
    lines = [f"# Generator bake-off: {cfg.name}", "",
             f"Specs: {cfg.n_specs} seeds; languages: {', '.join(cfg.languages)}; judge: {cfg.judge_model}.", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in table:
        lines.append("| " + " | ".join("" if r[c] is None else str(r[c]) for c in cols) + " |")
    lines += ["", "## Selection", "", f"Winner: **{decision['winner'] or 'none eligible'}**", ""]
    for c, s in decision["candidates"].items():
        lines.append(f"- {c}: eligible={s['eligible']}, mean quality={s['mean_quality']}, "
                     f"worst={s['worst_quality']}, round-trip={s['mean_roundtrip']}"
                     + (f"; {'; '.join(s['reasons'])}" if s["reasons"] else ""))
    return "\n".join(lines) + "\n"
