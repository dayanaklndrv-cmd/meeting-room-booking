import asyncio
import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from src.core.config import get_settings
from src.core.security import hash_password
from src.db.session import dispose_engine
from src.integrations.calendar import CalendarClient
from src.services.expiration import expiration_worker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    stop = asyncio.Event()

    logger.info("Application startup")

    try:
        app.state.dummy_password_hash = await hash_password(secrets.token_hex(32))

        async with httpx.AsyncClient(
            base_url=settings.calendar_base_url.rstrip("/") + "/",
            timeout=httpx.Timeout(
                connect=settings.calendar_connect_timeout,
                read=settings.calendar_read_timeout,
                write=2.0,
                pool=2.0,
            ),
        ) as client:
            app.state.calendar = CalendarClient(
                client,
                ttl=settings.calendar_cache_ttl_seconds,
                failure_ttl=settings.calendar_failure_ttl_seconds,
                total_timeout=settings.calendar_total_timeout,
                max_entries=settings.calendar_cache_max_entries,
            )

            worker = asyncio.create_task(expiration_worker(stop), name="expire-pending")

            try:
                yield
            finally:
                stop.set()
                await worker

    finally:
        await dispose_engine()
        logger.info("Application shutdown")
