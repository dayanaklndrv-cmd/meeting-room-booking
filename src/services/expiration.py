import asyncio
import logging
from contextlib import suppress
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import SQLAlchemyError

from src.core.config import get_settings
from src.db.session import session_factory
from src.repositories.booking import BookingRepository

logger = logging.getLogger(__name__)


async def expire_pending_bookings() -> None:
    settings = get_settings()

    cutoff = datetime.now(UTC) - timedelta(seconds=settings.booking_expiration_seconds)

    async with session_factory() as session, session.begin():
        await BookingRepository(session).expire(cutoff)


async def expiration_worker(stop: asyncio.Event) -> None:
    settings = get_settings()

    while not stop.is_set():
        try:
            await expire_pending_bookings()
        except asyncio.CancelledError:
            raise
        except (SQLAlchemyError, OSError, TimeoutError) as error:
            logger.error(
                "Expiration worker failed: %s",
                type(error).__name__,
            )

        with suppress(TimeoutError):
            await asyncio.wait_for(
                stop.wait(), timeout=settings.expiration_check_interval
            )
