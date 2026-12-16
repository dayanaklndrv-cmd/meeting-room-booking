import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.core.security import hash_password
from src.db.session import dispose_engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown."""
    logger.info("Application startup")

    try:
        app.state.dummy_password_hash = await hash_password(secrets.token_hex(32))

        yield

    finally:
        await dispose_engine()

        logger.info("Application shutdown")
