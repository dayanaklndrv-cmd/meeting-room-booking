import asyncio
from datetime import date
from unittest.mock import AsyncMock

import httpx
import pytest

from src.integrations.calendar import CalendarClient

pytestmark = pytest.mark.asyncio
MONDAY = date(2027, 1, 11)
SATURDAY = date(2027, 1, 16)


async def test_calendar_success_shared_and_cached():
    calls = 0

    async def handler(request):
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return httpx.Response(200, text="0")

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http)
        assert (
            await asyncio.gather(*(calendar.is_working_day(MONDAY) for _ in range(30)))
            == [(True, False)] * 30
        )
        assert await calendar.is_working_day(MONDAY) == (True, False)
        assert calls == 1


async def test_calendar_different_dates_do_not_wait_for_slow_lookup():
    release = asyncio.Event()
    started = asyncio.Event()

    async def handler(request):
        if request.url.path.endswith("20270111"):
            started.set()
            await release.wait()
        return httpx.Response(200, text="0")

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http)
        slow = asyncio.create_task(calendar.is_working_day(MONDAY))
        try:
            await asyncio.wait_for(started.wait(), timeout=1)
            assert await asyncio.wait_for(
                calendar.is_working_day(SATURDAY), timeout=1
            ) == (True, False)
        finally:
            release.set()
            await slow


@pytest.mark.parametrize("code", [400, 404, 429])
async def test_calendar_does_not_retry_client_errors(code):
    handler = AsyncMock(return_value=httpx.Response(code))

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http)
        assert await calendar.is_working_day(MONDAY) == (True, True)
    assert handler.await_count == 1


async def test_calendar_retries_server_error_and_uses_recovered_answer():
    handler = AsyncMock(
        side_effect=[httpx.Response(503), httpx.Response(200, text="1")]
    )

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http)
        assert await calendar.is_working_day(MONDAY) == (False, False)
    assert handler.await_count == 2


@pytest.mark.parametrize("day,working", [(MONDAY, True), (SATURDAY, False)])
async def test_calendar_failure_is_marked_and_temporarily_cached(day, working):
    handler = AsyncMock(side_effect=httpx.ReadTimeout("test timeout"))

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http)
        assert await calendar.is_working_day(day) == (working, True)
        assert await calendar.is_working_day(day) == (working, True)
    assert handler.await_count == 3


async def test_calendar_total_timeout_bounds_slow_transport():
    async def handler(request):
        await asyncio.sleep(10)
        return httpx.Response(200, text="1")

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http, total_timeout=0.03)
        assert await asyncio.wait_for(calendar.is_working_day(MONDAY), timeout=1) == (
            True,
            True,
        )


async def test_calendar_ttl_and_cache_bound(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("src.integrations.calendar.monotonic", lambda: clock[0])
    handler = AsyncMock(return_value=httpx.Response(200, text="0"))

    async with httpx.AsyncClient(
        base_url="http://calendar", transport=httpx.MockTransport(handler)
    ) as http:
        calendar = CalendarClient(http, ttl=10, max_entries=1)
        await calendar.is_working_day(MONDAY)
        clock[0] += 9
        await calendar.is_working_day(MONDAY)
        assert handler.await_count == 1
        clock[0] += 2
        await calendar.is_working_day(MONDAY)
        assert handler.await_count == 2
        await calendar.is_working_day(SATURDAY)
        await calendar.is_working_day(MONDAY)
        assert handler.await_count == 4
        assert len(calendar.cache) == 1
