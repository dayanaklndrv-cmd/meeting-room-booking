import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError

from src.core.config import get_settings
from src.db.session import session_factory
from src.models.booking import Booking

logger = logging.getLogger(__name__)


async def expire_pending_bookings() -> None:
    settings = get_settings()

    cutoff = datetime.now(UTC) - timedelta(seconds=settings.booking_expiration_seconds)

    async with session_factory() as session, session.begin():
        await session.execute(
            update(Booking)
            .where(
                Booking.status == "pending",
                Booking.created_at <= cutoff,
            )
            .values(status="cancelled")
        )


async def expiration_worker() -> None:
    settings = get_settings()

    while True:
        try:
            await expire_pending_bookings()
        except asyncio.CancelledError:
            raise
        except SQLAlchemyError as error:
            logger.error(
                "Expiration worker failed: %s",
                type(error).__name__,
            )

        await asyncio.sleep(settings.expiration_check_interval)
