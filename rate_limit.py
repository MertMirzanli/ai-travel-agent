"""Keeps the app under the free tier's requests per minute. Requests over the limit wait for
their turn: a plan that takes longer is better than one that fails."""
import asyncio
import threading
import time
from collections import deque

from langchain_core.rate_limiters import BaseRateLimiter

WINDOW_S = 60


class PerMinute(BaseRateLimiter):
    """Shared by all visitors, who each run in a thread and event loop of their own."""

    def __init__(self, requests: int):
        self.requests = requests
        self._sent: deque[float] = deque()
        self._lock = threading.Lock()

    def wait_for(self, room: int = 1) -> float:
        """Seconds until this many requests may be sent."""
        with self._lock:
            return self._wait(room, time.monotonic())

    def _wait(self, room: int, now: float) -> float:
        while self._sent and now - self._sent[0] >= WINDOW_S:
            self._sent.popleft()
        too_many = len(self._sent) + room - self.requests
        return self._sent[too_many - 1] + WINDOW_S - now if too_many > 0 else 0

    def _take(self) -> float:
        with self._lock:
            now = time.monotonic()
            wait = self._wait(1, now)
            if not wait:
                self._sent.append(now)
            return wait

    def acquire(self, *, blocking: bool = True) -> bool:
        while wait := self._take():
            if not blocking:
                return False
            time.sleep(wait)
        return True

    async def aacquire(self, *, blocking: bool = True) -> bool:
        while wait := self._take():
            if not blocking:
                return False
            await asyncio.sleep(wait)
        return True
