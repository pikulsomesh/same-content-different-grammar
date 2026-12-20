"""Thread-safe token-bucket limiter for requests per minute and tokens per minute.

``RateLimiter.acquire(tokens)`` blocks until one request (and an estimated
``tokens`` count) fits in both buckets. ``penalize()`` halves the request rate
for a cool-down period after a 429, then it recovers in steps; NVIDIA does not
publish its limits, so the client adapts to what the server enforces.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable


class TokenBucket:
    def __init__(self, rate_per_min: float, burst: float | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self.rate = rate_per_min / 60.0
        self.capacity = burst if burst is not None else max(1.0, rate_per_min / 6)  # 10 s of burst
        self.tokens = self.capacity
        self.clock = clock
        self.t = clock()

    def _refill(self) -> None:
        now = self.clock()
        self.tokens = min(self.capacity, self.tokens + (now - self.t) * self.rate)
        self.t = now

    def wait_time(self, n: float) -> float:
        self._refill()
        n = min(n, self.capacity)
        return 0.0 if self.tokens >= n else (n - self.tokens) / self.rate

    def take(self, n: float) -> None:
        self.tokens -= min(n, self.capacity)


class RateLimiter:
    def __init__(self, rpm: float, tpm: float | None = None,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.base_rpm = rpm
        self.req = TokenBucket(rpm, clock=clock)
        self.tok = TokenBucket(tpm, burst=tpm / 6, clock=clock) if tpm else None
        self.clock, self.sleep = clock, sleep
        self.lock = threading.Lock()
        self.penalty_until = 0.0

    def acquire(self, tokens: float = 0.0) -> None:
        while True:
            with self.lock:
                self._maybe_recover()
                w = self.req.wait_time(1)
                if self.tok is not None:
                    w = max(w, self.tok.wait_time(tokens))
                if w <= 0:
                    self.req.take(1)
                    if self.tok is not None:
                        self.tok.take(tokens)
                    return
            self.sleep(min(w, 5.0))

    def penalize(self, cooldown_s: float = 120.0) -> None:
        with self.lock:
            new = max(1.0, self.req.rate * 60 / 2)
            self.req.rate = new / 60
            self.req.tokens = min(self.req.tokens, 0.0)
            self.penalty_until = self.clock() + cooldown_s

    def _maybe_recover(self) -> None:
        if self.penalty_until and self.clock() >= self.penalty_until:
            cur = self.req.rate * 60
            nxt = min(self.base_rpm, cur * 1.25)
            self.req.rate = nxt / 60
            self.penalty_until = 0.0 if nxt >= self.base_rpm else self.clock() + 60.0

    @property
    def current_rpm(self) -> float:
        return self.req.rate * 60
