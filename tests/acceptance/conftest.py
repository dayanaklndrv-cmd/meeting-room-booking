"""Original fixtures plus HTTP-only cleanup of bookings created by each test."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest_asyncio
from dotenv import dotenv_values

from tests.conftest import (
    MSK,
    assert_error_shape,
    idem,
    next_working_day,
    slot,
)

__all__ = ["MSK", "assert_error_shape", "idem", "next_working_day", "slot"]


@asynccontextmanager
async def tracked_bookings(
    client: httpx.AsyncClient,
) -> AsyncIterator[httpx.AsyncClient]:
    created_ids: set[int] = set()

    async def record(response: httpx.Response) -> None:
        if (
            response.request.method == "POST"
            and response.request.url.path.rstrip("/").endswith("/bookings")
            and response.status_code == 201
        ):
            await response.aread()
            created_ids.add(response.json()["id"])

    client.event_hooks["response"].append(record)
    try:
        yield client
    finally:
        client.event_hooks["response"].remove(record)
        # Only ids returned by creation in this test are touched. No SQL, no resets.
        for booking_id in created_ids:
            response = await client.get(f"/bookings/{booking_id}")
            response.raise_for_status()
            if response.json()["status"] != "cancelled":
                cancelled = await client.post(f"/bookings/{booking_id}/cancel")
                if cancelled.status_code == 409:
                    # A pending booking may have expired between GET and cancel.
                    current = await client.get(f"/bookings/{booking_id}")
                    current.raise_for_status()
                    if current.json()["status"] == "cancelled":
                        continue
                cancelled.raise_for_status()


@pytest_asyncio.fixture
async def alice(alice):
    async with tracked_bookings(alice) as client:
        yield client


@pytest_asyncio.fixture
async def bob(bob):
    async with tracked_bookings(bob) as client:
        yield client


@pytest_asyncio.fixture
async def admin(admin):
    async with tracked_bookings(admin) as client:
        yield client


@pytest_asyncio.fixture
async def calendar(calendar):
    """Use the documented short cache TTL of the local stub deployment."""
    config = dotenv_values(".env")
    ttl = float(
        os.environ.get(
            "CALENDAR_CACHE_TTL_SECONDS",
            config.get("CALENDAR_CACHE_TTL_SECONDS") or "1",
        )
    )
    failure_ttl = float(
        os.environ.get(
            "CALENDAR_FAILURE_TTL_SECONDS",
            config.get("CALENDAR_FAILURE_TTL_SECONDS") or "0",
        )
    )

    async def set_mode(mode: str) -> None:
        await calendar(mode)
        # Do not confuse a still-valid cached answer with an outage.
        await asyncio.sleep(max(ttl, failure_ttl) + 0.05)

    yield set_mode
