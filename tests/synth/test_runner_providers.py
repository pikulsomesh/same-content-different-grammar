import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from scdg.synth.anthropic_batch import ingest_results, to_request, write_batch
from scdg.synth.providers import MockProvider, OpenAICompatibleProvider, ProviderConfig, ProviderError, make_provider
from scdg.synth.ratelimit import RateLimiter
from scdg.synth.runner import Budget, Runner, done_ids, read_jsonl


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_rate_limiter_paces_requests():
    clk = FakeClock()
    lim = RateLimiter(rpm=60, clock=clk, sleep=clk.sleep)  # 1/s, burst 10
    for _ in range(30):
        lim.acquire()
    assert 19 <= clk.t <= 21  # 10 burst + 20 at 1/s


def test_rate_limiter_penalty_and_recovery():
    clk = FakeClock()
    lim = RateLimiter(rpm=40, clock=clk, sleep=clk.sleep)
    lim.penalize(cooldown_s=10)
    assert lim.current_rpm == 20
    clk.t += 11
    lim.acquire()
    assert lim.current_rpm == 25


def _jobs(n):
    return [{"job_id": f"j{i}", "stage": "other", "messages": [{"role": "user", "content": "hi"}]} for i in range(n)]


def test_runner_resumes_and_skips_done(tmp_path):
    out = tmp_path / "o.jsonl"
    r1 = Runner(MockProvider(), out, live=False, workers=1, log=lambda *_: None)
    r1.run(_jobs(5))
    with open(out, "a") as f:
        f.write('{"job_id": "torn')  # a killed run can leave half a line
    r2 = Runner(MockProvider(), out, live=False, workers=2, log=lambda *_: None)
    st = r2.run(_jobs(8))
    assert st.skipped == 5 and st.ok == 3
    assert done_ids(out) == {f"j{i}" for i in range(8)}


def test_runner_retries_then_succeeds(tmp_path):
    out = tmp_path / "o.jsonl"
    sleeps = []
    r = Runner(MockProvider(fail_every=2), out, live=False, workers=1, sleep=sleeps.append,
               log=lambda *_: None, limiter=RateLimiter(6000))
    st = r.run(_jobs(4))
    assert st.ok == 4 and st.retries >= 1 and st.failed == 0
    assert len(read_jsonl(out.with_suffix(".errors.jsonl"))) == st.retries


def test_runner_budget_stops(tmp_path):
    r = Runner(MockProvider(), tmp_path / "o.jsonl", live=False, workers=1, budget=Budget(max_requests=3),
               log=lambda *_: None)
    st = r.run(_jobs(10))
    assert st.ok == 3 and st.stopped_reason == "max_requests=3"


def test_live_requires_key(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="NVIDIA_API_KEY is not set"):
        make_provider("nvidia-gemma-4-31b", live=True)
    assert isinstance(make_provider("nvidia-gemma-4-31b", live=False), MockProvider)


class _Handler(BaseHTTPRequestHandler):
    calls = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.calls.append((self.path, self.headers.get("Authorization"), body))
        if len(_Handler.calls) == 1:
            self.send_response(429)
            self.send_header("Retry-After", "0")
            self.end_headers()
            self.wfile.write(b'{"error":"slow down"}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"model": body["model"], "choices": [
            {"message": {"content": "teksto"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 3}}).encode())

    def log_message(self, *a):
        pass


def test_openai_compatible_provider_against_stub(tmp_path):
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cfg = ProviderConfig(name="stub", base_url=f"http://127.0.0.1:{srv.server_port}/v1", model="m",
                             api_key_env=None, rpm=6000, price_in=1.0, price_out=2.0,
                             params={"temperature": 0.5, "max_tokens": 50})
        prov = OpenAICompatibleProvider(cfg, api_key="k")
        out = tmp_path / "o.jsonl"
        st = Runner(prov, out, live=True, workers=1, sleep=lambda s: None, log=lambda *_: None).run(_jobs(1))
        assert st.ok == 1 and st.retries == 1
        row = read_jsonl(out)[0]
        assert row["text"] == "teksto" and row["tokens_in"] == 11 and row["provider"] == "stub"
        assert row["cost_usd"] == pytest.approx((11 * 1 + 3 * 2) / 1e6)
        path, auth, body = _Handler.calls[-1]
        assert path == "/v1/chat/completions" and auth == "Bearer k"
        assert body["temperature"] == 0.5 and body["model"] == "m"
    finally:
        srv.shutdown()


def test_anthropic_batch_roundtrip(tmp_path):
    job = {"job_id": "abc", "stage": "judge", "prompt_id": "judge/v1", "meta": {"lang": "hin"},
           "messages": [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]}
    req = to_request(job)
    assert req["custom_id"] == "judge-abc"
    assert req["params"]["system"] == "S" and req["params"]["messages"] == [{"role": "user", "content": "U"}]
    assert req["params"]["model"] == "claude-opus-5-5" and "temperature" not in req["params"]
    p = tmp_path / "b.jsonl"
    assert write_batch([job], p) == 1
    res = tmp_path / "r.jsonl"
    res.write_text(json.dumps({"custom_id": "judge-abc", "result": {"type": "succeeded", "message": {
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": '{"fluency": 4}'}],
        "stop_reason": "end_turn", "usage": {"input_tokens": 5, "output_tokens": 7}}}}) + "\n")
    rows = ingest_results(res, p.with_suffix(".jobs.jsonl"))
    assert rows[0]["text"] == '{"fluency": 4}' and rows[0]["meta"] == {"lang": "hin"} and rows[0]["status"] == "ok"
