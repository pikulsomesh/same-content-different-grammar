"""Resumable, rate-limited, budget-capped job runner.

A job is one chat request: ``{"job_id", "stage", "messages", "meta", "params"?}``.
Results are appended to a JSONL file, one line per finished job, flushed and
fsynced, so the run can be killed at any moment and restarted with the same
command: jobs whose ``job_id`` already has an ``ok`` row are skipped. Failures
go to ``<out>.errors.jsonl``; a job is retried with exponential backoff on
429/5xx/network errors and given up after ``max_attempts`` (it is retried
again on the next run).

Every row records provider preset, model, sampling parameters, prompt id,
token usage and estimated cost, so the paper can report which provider served
each language (brief section 8g).
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import threading
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .providers import Provider, ProviderError
from .ratelimit import RateLimiter


def job_id(*parts: Any) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:20]


def read_jsonl(path: Path | str) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # a torn last line from a killed run
    return out


def done_ids(path: Path | str) -> set[str]:
    return {r["job_id"] for r in read_jsonl(path) if r.get("status") == "ok"}


class _Writer:
    """Append-only JSONL writer; the file is created on the first write."""

    def __init__(self, path: Path):
        self.path = path
        self.f = None
        self.lock = threading.Lock()

    def write(self, row: dict[str, Any]) -> None:
        line = json.dumps(row, ensure_ascii=False) + "\n"
        with self.lock:
            if self.f is None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                torn = False
                if self.path.exists() and self.path.stat().st_size:
                    with open(self.path, "rb") as fb:
                        fb.seek(-1, os.SEEK_END)
                        torn = fb.read(1) != b"\n"
                self.f = open(self.path, "a", encoding="utf-8")
                if torn:  # a killed run left half a line; start ours on a fresh one
                    self.f.write("\n")
            self.f.write(line)
            self.f.flush()
            os.fsync(self.f.fileno())

    def close(self) -> None:
        if self.f is not None:
            self.f.close()


@dataclass
class Budget:
    max_requests: int | None = None
    max_cost_usd: float | None = None
    max_tokens_out: int | None = None


@dataclass
class RunStats:
    submitted: int = 0
    ok: int = 0
    failed: int = 0
    skipped: int = 0
    retries: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    stopped_reason: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def as_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if k != "lock"}


class Runner:
    def __init__(self, provider: Provider, out_path: Path | str, *, live: bool,
                 limiter: RateLimiter | None = None, workers: int = 4, max_attempts: int = 5,
                 budget: Budget | None = None, base_backoff_s: float = 2.0,
                 sleep: Callable[[float], None] = time.sleep, log: Callable[[str], None] = print):
        self.p = provider
        self.out = Path(out_path)
        self.err = self.out.with_suffix(".errors.jsonl")
        self.live = live
        cfg = provider.config
        self.limiter = limiter or RateLimiter(cfg.rpm, cfg.tpm)
        self.workers, self.max_attempts = workers, max_attempts
        self.budget = budget or Budget()
        self.base_backoff_s, self.sleep, self.log = base_backoff_s, sleep, log
        self.stats = RunStats()
        self._stop = threading.Event()

    def _over_budget(self) -> str | None:
        b, s = self.budget, self.stats
        if b.max_requests is not None and s.submitted >= b.max_requests:
            return f"max_requests={b.max_requests}"
        if b.max_cost_usd is not None and s.cost_usd >= b.max_cost_usd:
            return f"max_cost_usd={b.max_cost_usd}"
        if b.max_tokens_out is not None and s.tokens_out >= b.max_tokens_out:
            return f"max_tokens_out={b.max_tokens_out}"
        return None

    def _one(self, job: dict[str, Any], w: _Writer, ew: _Writer) -> None:
        cfg = self.p.config
        meta = {**job.get("meta", {}), "stage": job["stage"], "job_id": job["job_id"]}
        est = sum(len(m["content"]) for m in job["messages"]) / 3 + cfg.params.get("max_tokens", 1024)
        for attempt in range(1, self.max_attempts + 1):
            if self._stop.is_set():
                return
            with self.stats.lock:
                reason = self._over_budget()
                if reason:
                    self.stats.stopped_reason = reason
                    self._stop.set()
                    return
                self.stats.submitted += 1
            self.limiter.acquire(est)
            try:
                c = self.p.complete(job["messages"], job.get("params"), meta)
            except ProviderError as e:
                ew.write({"job_id": job["job_id"], "stage": job["stage"], "provider": cfg.name,
                          "attempt": attempt, "status": e.status, "error": str(e)[:500], "ts": _now()})
                if e.status == 429:
                    self.limiter.penalize()
                if not e.retryable or attempt == self.max_attempts:
                    with self.stats.lock:
                        self.stats.failed += 1
                    return
                with self.stats.lock:
                    self.stats.retries += 1
                delay = e.retry_after if e.retry_after is not None else self.base_backoff_s * 2 ** (attempt - 1)
                self.sleep(min(300.0, delay * (1 + 0.25 * random.random())))
                continue
            cost = cfg.cost(c.tokens_in, c.tokens_out) if self.live else 0.0
            row = {
                "job_id": job["job_id"], "status": "ok", "stage": job["stage"],
                "provider": cfg.name, "model": c.model, "live": self.live,
                "params": {**cfg.params, **(job.get("params") or {})},
                "prompt_id": job.get("prompt_id"), "meta": job.get("meta", {}),
                "text": c.text, "finish_reason": c.finish_reason,
                "tokens_in": c.tokens_in, "tokens_out": c.tokens_out, "cost_usd": round(cost, 6),
                "latency_s": c.latency_s, "request_id": c.request_id, "attempt": attempt, "ts": _now(),
            }
            w.write(row)
            with self.stats.lock:
                self.stats.ok += 1
                self.stats.tokens_in += c.tokens_in
                self.stats.tokens_out += c.tokens_out
                self.stats.cost_usd += cost
            return

    def run(self, jobs: Iterable[dict[str, Any]]) -> RunStats:
        done = done_ids(self.out)
        todo = []
        for j in jobs:
            if j["job_id"] in done:
                self.stats.skipped += 1
            else:
                todo.append(j)
        self.log(f"[{self.p.config.name}] {len(todo)} jobs to run, {self.stats.skipped} already done "
                 f"({'LIVE' if self.live else 'dry run, mock provider'}) -> {self.out}")
        w, ew = _Writer(self.out), _Writer(self.err)
        try:
            if self.workers <= 1:
                for j in todo:
                    if self._stop.is_set():
                        break
                    self._one(j, w, ew)
            else:
                with ThreadPoolExecutor(self.workers) as ex:
                    list(ex.map(lambda j: self._one(j, w, ew), todo))
        except KeyboardInterrupt:
            self._stop.set()
            self.stats.stopped_reason = "interrupted"
        finally:
            w.close()
            ew.close()
        self.log(f"[{self.p.config.name}] {json.dumps(self.stats.as_dict())}")
        return self.stats


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def throughput(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Output tokens per UTC day per provider (the brief's fallback trigger is <30M/day for a week)."""
    out: dict[str, dict[str, float]] = {}
    for r in rows:
        if r.get("status") != "ok":
            continue
        day = r["ts"][:10]
        out.setdefault(r["provider"], {}).setdefault(day, 0)
        out[r["provider"]][day] += r.get("tokens_out", 0)
    return out
