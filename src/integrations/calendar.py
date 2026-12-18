import asyncio
import random
from collections import OrderedDict
from datetime import date
from time import monotonic

import httpx


class CalendarClient:
    """Bounded TTL cache and one active lookup per day, without a global I/O lock."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        ttl: float = 3600,
        failure_ttl: float = 5,
        total_timeout: float = 8,
        max_entries: int = 4096,
    ) -> None:
        self.client = client
        self.ttl = ttl
        self.failure_ttl = failure_ttl
        self.total_timeout = total_timeout
        self.max_entries = max_entries
        self.cache: OrderedDict[date, tuple[bool, bool, float]] = OrderedDict()
        self._locks: dict[date, tuple[asyncio.Lock, int]] = {}

    def _cached(self, day: date) -> tuple[bool, bool] | None:
        entry = self.cache.get(day)
        if entry is None:
            return None
        working, stale, expires = entry
        if expires <= monotonic():
            del self.cache[day]
            return None
        self.cache.move_to_end(day)
        return working, stale

    async def is_working_day(self, day: date) -> tuple[bool, bool]:
        cached = self._cached(day)
        if cached is not None:
            return cached

        # Reference counting prevents removing a lock while another request waits.
        lock, count = self._locks.get(day, (asyncio.Lock(), 0))
        self._locks[day] = lock, count + 1
        try:
            async with lock:
                cached = self._cached(day)
                if cached is not None:
                    return cached
                try:
                    async with asyncio.timeout(self.total_timeout):
                        working = await self._lookup(day)
                except TimeoutError:
                    working = None

                stale = working is None
                if stale:
                    working = day.weekday() < 5
                ttl = self.failure_ttl if stale else self.ttl
                if ttl:
                    self.cache[day] = working, stale, monotonic() + ttl
                    self.cache.move_to_end(day)
                    while len(self.cache) > self.max_entries:
                        self.cache.popitem(last=False)
                return working, stale
        finally:
            _, count = self._locks[day]
            if count == 1:
                del self._locks[day]
            else:
                self._locks[day] = lock, count - 1

    async def _lookup(self, day: date) -> bool | None:
        for attempt in range(3):
            try:
                response = await self.client.get(day.strftime("%Y%m%d"))
                if response.status_code == 200:
                    value = response.text.strip()
                    return value == "0" if value in {"0", "1"} else None
                if response.status_code < 500:
                    return None
            except (
                httpx.TimeoutException,
                httpx.NetworkError,
                httpx.RemoteProtocolError,
            ):
                pass

            if attempt < 2:
                await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.1))
        return None
