import asyncio
import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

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
    worker = None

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
            app.state.calendar = CalendarClient(client)

            worker = asyncio.create_task(expiration_worker())

            try:
                yield
            finally:
                worker.cancel()

                with suppress(asyncio.CancelledError):
                    await worker

    finally:
        await dispose_engine()
        logger.info("Application shutdown")
