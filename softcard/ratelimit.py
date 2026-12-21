"""In-memory sliding-window rate limiter (per client IP).

The container runs a single Gunicorn worker (with threads), so one in-memory
store is shared by every request.
"""

import threading
import time
from collections import deque
from typing import Deque, Dict


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 3600):
        self.limit = limit
        self.window = window_seconds
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def full(self, key: str) -> bool:
        """True if `key` used up its limit, without counting this call.
        With allow() after a failure only, this limits failures (wrong codes)."""
        if self.limit <= 0:
            return False
        now = time.monotonic()
        with self._lock:
            hits = self._hits.get(key)
            return bool(hits) and sum(1 for t in hits if now - t <= self.window) >= self.limit

    def allow(self, key: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            if len(self._hits) > 10000:   # bound memory: drop idle clients
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    del self._hits[k]
            return True
