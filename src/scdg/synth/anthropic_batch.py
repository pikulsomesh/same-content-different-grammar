"""Claude judging through the Message Batches API (50% cheaper, asynchronous).

Claude only *judges* (fluency, faithfulness, round-trip extraction); its outputs
never enter training data or the released corpus. This module writes and reads
batch files; ``submit`` and ``download`` call the API and need the ``anthropic``
package plus credentials (``ant auth login`` or ``ANTHROPIC_API_KEY``). Nothing
calls the API unless you run those two commands yourself.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

DEFAULT_JUDGE_MODEL = "claude-opus-5-5"


def to_request(job: dict[str, Any], model: str = DEFAULT_JUDGE_MODEL, max_tokens: int = 4000,
               effort: str = "low") -> dict[str, Any]:
    system = "\n\n".join(m["content"] for m in job["messages"] if m["role"] == "system")
    msgs = [{"role": m["role"], "content": m["content"]} for m in job["messages"] if m["role"] != "system"]
    params: dict[str, Any] = {"model": model, "max_tokens": max_tokens, "messages": msgs,
                              "output_config": {"effort": effort}}
    if system:
        params["system"] = system
    return {"custom_id": f"{job['stage'][:12]}-{job['job_id']}", "params": params}


def write_batch(jobs: Iterable[dict[str, Any]], path: Path | str, sidecar: Path | str | None = None,
                **kw: Any) -> int:
    """Write one JSON request per line, plus a sidecar mapping custom_id -> job meta."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    side = Path(sidecar) if sidecar else path.with_suffix(".jobs.jsonl")
    n = 0
    with open(path, "w", encoding="utf-8") as f, open(side, "w", encoding="utf-8") as g:
        for job in jobs:
            req = to_request(job, **kw)
            f.write(json.dumps(req, ensure_ascii=False) + "\n")
            g.write(json.dumps({"custom_id": req["custom_id"], "job_id": job["job_id"], "stage": job["stage"],
                                "prompt_id": job.get("prompt_id"), "meta": job.get("meta", {}),
                                "model": req["params"]["model"]}, ensure_ascii=False) + "\n")
            n += 1
    return n


def ingest_results(results_path: Path | str, sidecar: Path | str) -> list[dict[str, Any]]:
    """Turn batch result lines into runner-style rows (status ok/failed, text, usage)."""
    jobs = {}
    with open(sidecar, encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            jobs[j["custom_id"]] = j
    rows = []
    with open(results_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            j = jobs.get(r["custom_id"])
            if j is None:
                continue
            res = r.get("result", {})
            row = {"job_id": j["job_id"], "stage": j["stage"], "provider": "anthropic-batch",
                   "model": j["model"], "live": True, "prompt_id": j.get("prompt_id"), "meta": j["meta"]}
            if res.get("type") == "succeeded":
                msg = res["message"]
                text = "".join(b.get("text", "") for b in msg.get("content", []) if b.get("type") == "text")
                usage = msg.get("usage", {})
                row.update(status="ok", text=text, finish_reason=msg.get("stop_reason"),
                           tokens_in=usage.get("input_tokens", 0), tokens_out=usage.get("output_tokens", 0))
            else:
                row.update(status="failed", error=json.dumps(res)[:500])
            rows.append(row)
    return rows


def submit(batch_path: Path | str) -> str:  # pragma: no cover - live API
    import anthropic

    client = anthropic.Anthropic()
    with open(batch_path, encoding="utf-8") as f:
        requests = [json.loads(line) for line in f if line.strip()]
    batch = client.messages.batches.create(requests=requests)
    return batch.id


def download(batch_id: str, out_path: Path | str) -> str:  # pragma: no cover - live API
    import anthropic

    client = anthropic.Anthropic()
    status = client.messages.batches.retrieve(batch_id).processing_status
    if status != "ended":
        return status
    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(r.to_json(indent=None) + "\n" for r in client.messages.batches.results(batch_id))
    return status
