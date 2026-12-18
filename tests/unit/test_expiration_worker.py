import asyncio

import pytest

from src.services import expiration


@pytest.mark.asyncio
async def test_worker_finishes_current_iteration_before_shutdown(monkeypatch):
    started = asyncio.Event()
    release = asyncio.Event()
    completed = asyncio.Event()
    stop = asyncio.Event()
    calls = 0

    async def tick():
        nonlocal calls
        calls += 1
        started.set()
        await release.wait()
        completed.set()

    monkeypatch.setattr(expiration, "expire_pending_bookings", tick)
    task = asyncio.create_task(expiration.expiration_worker(stop))
    try:
        await asyncio.wait_for(started.wait(), timeout=1)
        stop.set()
        await asyncio.sleep(0)
        assert not task.done()
    finally:
        release.set()
        stop.set()
        await asyncio.wait_for(task, timeout=1)

    assert completed.is_set()
    assert calls == 1
