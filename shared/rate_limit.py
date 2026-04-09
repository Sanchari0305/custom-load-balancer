"""Simple in-memory rate limiting for the L7 proxy."""

import threading
import time


class FixedWindowRateLimiter:
    def __init__(self, window_seconds, max_requests):
        self.window_seconds = window_seconds
        self.max_requests = max_requests
        self._records = {}
        self._lock = threading.Lock()

    def allow(self, key, window_seconds=None, max_requests=None):
        window_seconds = window_seconds or self.window_seconds
        max_requests = max_requests or self.max_requests
        now = time.time()
        with self._lock:
            window_start, count = self._records.get(key, (now, 0))
            if now - window_start >= window_seconds:
                window_start, count = now, 0

            count += 1
            self._records[key] = (window_start, count)
            return count <= max_requests
