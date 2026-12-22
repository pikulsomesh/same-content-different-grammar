"""Chat-completion providers.

NVIDIA build (``integrate.api.nvidia.com``), Amazon Bedrock's ``bedrock-mantle``
endpoint and local servers such as ``mlx_lm.server`` all speak the OpenAI Chat
Completions protocol, so one stdlib HTTP client covers them. ``MockProvider``
returns deterministic, well-formed replies for dry runs and tests.

Presets were checked on 2026-12-20 (see docs/synthetic-generation.md); verify
model IDs and prices again before a live run.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ProviderConfig:
    name: str                      # preset key, recorded in every output row
    base_url: str
    model: str
    api_key_env: str | None        # environment variable holding the key; None for local servers
    rpm: float = 30.0
    tpm: float | None = None
    price_in: float = 0.0          # USD per million input tokens
    price_out: float = 0.0         # USD per million output tokens
    params: dict[str, Any] = field(default_factory=dict)
    timeout_s: float = 180.0
    notes: str = ""

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in * self.price_in + tokens_out * self.price_out) / 1e6


# Sampling settings follow each model card's recommendation; they are frozen per
# provider preset so the corpus uses one model, one version, one setting.
PRESETS: dict[str, ProviderConfig] = {
    "nvidia-gemma-4-31b": ProviderConfig(
        name="nvidia-gemma-4-31b", base_url="https://integrate.api.nvidia.com/v1",
        model="google/gemma-4-31b-it", api_key_env="NVIDIA_API_KEY", rpm=35,
        params={"temperature": 1.0, "top_p": 0.95, "max_tokens": 2048},
        notes="Free trial: internal evaluation only (bake-off), not for the released corpus.",
    ),
    "nvidia-qwen3.5-122b": ProviderConfig(
        name="nvidia-qwen3.5-122b", base_url="https://integrate.api.nvidia.com/v1",
        model="qwen/qwen3.5-122b-a10b", api_key_env="NVIDIA_API_KEY", rpm=35,
        params={"temperature": 0.7, "top_p": 0.8, "presence_penalty": 1.5, "max_tokens": 2048,
                "chat_template_kwargs": {"enable_thinking": False}},
        notes="Non-thinking mode settings from the Qwen3.5 card. Check that NVIDIA honours chat_template_kwargs.",
    ),
    "bedrock-gemma-4-31b": ProviderConfig(
        name="bedrock-gemma-4-31b", base_url="https://bedrock-mantle.us-east-1.api.aws/openai/v1",
        model="google.gemma-4-31b", api_key_env="AWS_BEARER_TOKEN_BEDROCK", rpm=60,
        price_in=0.14, price_out=0.40,
        params={"temperature": 1.0, "top_p": 0.95, "max_tokens": 2048},
        notes="Bedrock API key as bearer token. Path prefix per model card (/openai/v1 for Gemma 4).",
    ),
    "bedrock-gemma-4-26b-a4b": ProviderConfig(
        name="bedrock-gemma-4-26b-a4b", base_url="https://bedrock-mantle.us-east-1.api.aws/openai/v1",
        model="google.gemma-4-26b-a4b", api_key_env="AWS_BEARER_TOKEN_BEDROCK", rpm=60,
        price_in=0.13, price_out=0.40,
        params={"temperature": 1.0, "top_p": 0.95, "max_tokens": 2048},
    ),
    "local-gemma-4-26b-a4b": ProviderConfig(
        name="local-gemma-4-26b-a4b", base_url="http://127.0.0.1:8080/v1",
        model="google/gemma-4-26b-a4b-it", api_key_env=None, rpm=600,
        params={"temperature": 1.0, "top_p": 0.95, "max_tokens": 2048},
        notes="Self-hosted on the Mac Mini (e.g. a 4-bit MLX conversion behind mlx_lm.server); the default "
              "plan for the full corpus if the gate calls for it. Same model as bedrock-gemma-4-26b-a4b, so "
              "the bake-off result transfers. Check the exact repo id and measure tokens per second first.",
    ),
    "vllm-gemma-4-26b-a4b": ProviderConfig(
        name="vllm-gemma-4-26b-a4b", base_url="http://127.0.0.1:8000/v1",
        model="google/gemma-4-26B-A4B-it", api_key_env=None, rpm=6000, timeout_s=600.0,
        params={"temperature": 1.0, "top_p": 0.95, "max_tokens": 2048},
        notes="Same model and sampling as local-gemma-4-26b-a4b, served by vLLM on a rented GPU "
              "(notebooks/synth_corpus_colab.ipynb). vLLM batches many requests, so the client runs "
              "~128 workers; the checkpoint actually served (bf16 or FP8) is recorded in serve.json.",
    ),
    "local-apertus-8b": ProviderConfig(
        name="local-apertus-8b", base_url="http://127.0.0.1:8080/v1",
        model="swiss-ai/Apertus-v1.5-8B-Instruct", api_key_env=None, rpm=600,
        params={"temperature": 0.8, "top_p": 0.9, "max_tokens": 2048},
        notes="Apertus is not hosted on NVIDIA or Bedrock; serve it on the Mac Mini "
              "(e.g. mlx_lm.server). Accept its Acceptable Use Policy first. Check the exact repo id.",
    ),
}


class ProviderError(Exception):
    def __init__(self, message: str, status: int | None = None, retryable: bool = False,
                 retry_after: float | None = None):
        super().__init__(message)
        self.status, self.retryable, self.retry_after = status, retryable, retry_after


@dataclass
class Completion:
    text: str
    tokens_in: int
    tokens_out: int
    finish_reason: str | None
    model: str
    latency_s: float
    request_id: str | None = None


class Provider(Protocol):
    config: ProviderConfig

    def complete(self, messages: list[dict[str, str]], params: dict[str, Any] | None = None,
                 meta: dict[str, Any] | None = None) -> Completion: ...


class OpenAICompatibleProvider:
    def __init__(self, config: ProviderConfig, api_key: str | None = None):
        self.config = config
        key = api_key
        if key is None and config.api_key_env:
            key = os.environ.get(config.api_key_env)
            if not key:
                raise ProviderError(f"{config.api_key_env} is not set; refusing to run {config.name} live")
        self._key = key

    def complete(self, messages, params=None, meta=None) -> Completion:
        body = {"model": self.config.model, "messages": messages, **self.config.params, **(params or {})}
        req = urllib.request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     **({"Authorization": f"Bearer {self._key}"} if self._key else {})},
        )
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=self.config.timeout_s) as r:
                data = json.loads(r.read().decode())
                rid = r.headers.get("x-request-id") or r.headers.get("x-amzn-requestid")
        except urllib.error.HTTPError as e:
            ra = e.headers.get("retry-after") if e.headers else None
            try:
                ra_f = float(ra) if ra else None
            except ValueError:
                ra_f = None
            detail = e.read().decode(errors="replace")[:500]
            raise ProviderError(f"HTTP {e.code}: {detail}", status=e.code,
                                retryable=e.code in (408, 409, 425, 429) or e.code >= 500,
                                retry_after=ra_f) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise ProviderError(f"network: {e}", retryable=True) from None
        try:
            choice = data["choices"][0]
            text = choice["message"].get("content") or ""
        except (KeyError, IndexError, TypeError):
            raise ProviderError(f"malformed response: {str(data)[:300]}", retryable=True) from None
        usage = data.get("usage") or {}
        return Completion(text=text, tokens_in=int(usage.get("prompt_tokens", 0)),
                          tokens_out=int(usage.get("completion_tokens", 0)),
                          finish_reason=choice.get("finish_reason"), model=data.get("model", self.config.model),
                          latency_s=round(time.monotonic() - t0, 3), request_id=rid)


class MockProvider:
    """Deterministic offline provider. It answers by job stage (``meta['stage']``).

    spec_fill -> the seed's skeleton spec; realize -> pseudo-text in the target
    script; roundtrip_extract -> the original spec's content (perfect round trip);
    judge -> fixed middling scores. Use it to test the whole pipeline for $0.
    """

    def __init__(self, config: ProviderConfig | None = None, fail_every: int = 0):
        self.config = config or ProviderConfig(name="mock", base_url="mock://", model="mock", api_key_env=None, rpm=6000)
        self.calls = 0
        self.fail_every = fail_every

    def complete(self, messages, params=None, meta=None) -> Completion:
        from .checks import sample_text_in_script
        from .seeds import Seed, skeleton_spec

        self.calls += 1
        if self.fail_every and self.calls % self.fail_every == 0:
            raise ProviderError("mock 429", status=429, retryable=True, retry_after=0.0)
        meta = meta or {}
        stage = meta.get("stage")
        if stage == "spec_fill":
            text = json.dumps(skeleton_spec(Seed(**meta["seed"])))
        elif stage == "realize":
            n = int(meta.get("sentences", 6))
            text = sample_text_in_script(meta.get("script", "Latn"), n, seed=meta.get("job_id", ""))
        elif stage == "roundtrip_extract":
            s = meta["spec"]
            text = json.dumps({"entities": s["entities"], "events": s["events"],
                               "relations": s["relations"], "event_order": s["discourse"]["event_order"]})
        elif stage == "judge":
            text = json.dumps({"fluency": 3, "faithfulness": 3, "naturalness": 3, "flags": {}, "missing": [],
                               "added": [], "comment": "mock"})
        else:
            text = "ok"
        tin = sum(len(m["content"]) for m in messages) // 4
        return Completion(text=text, tokens_in=tin, tokens_out=len(text) // 4, finish_reason="stop",
                          model="mock", latency_s=0.0)


def make_provider(name: str, live: bool) -> Provider:
    if name not in PRESETS and name != "mock":
        raise KeyError(f"unknown provider {name!r}; presets: {sorted(PRESETS)}")
    if not live or name == "mock":
        cfg = PRESETS.get(name)
        return MockProvider(ProviderConfig(**{**cfg.__dict__, "rpm": 6000}) if cfg else None)
    return OpenAICompatibleProvider(PRESETS[name])
