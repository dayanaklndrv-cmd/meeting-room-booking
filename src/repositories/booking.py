from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.booking import Booking
from src.models.idempotency import IdempotencyKey
from src.models.user import User

ACTIVE_STATUSES = ("pending", "confirmed")


class BookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def lock_user(self, user_id: int) -> None:
        await self.session.execute(
            select(User.id).where(User.id == user_id).with_for_update()
        )

    async def get(self, booking_id: int, lock: bool = False):
        statement = select(Booking).where(Booking.id == booking_id)
        if lock:
            statement = statement.with_for_update()

        return await self.session.scalar(statement)

    async def get_idempotency(self, user_id: int, key: UUID):
        return await self.session.get(IdempotencyKey, (user_id, key))

    async def save_idempotency(self, **values):
        self.session.add(IdempotencyKey(**values))
        await self.session.flush()

    async def expire(self, cutoff: datetime):
        await self.session.execute(
            update(Booking)
            .where(
                Booking.status == "pending",
                Booking.created_at <= cutoff,
            )
            .values(status="cancelled")
        )

    async def count_active(self, user_id: int, now: datetime):
        return await self.session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(
                Booking.user_id == user_id,
                Booking.status.in_(ACTIVE_STATUSES),
                Booking.ends_at > now,
            )
        )

    async def overlapping(self, resource_id: int, start: datetime, end: datetime):
        result = await self.session.scalars(
            select(Booking)
            .where(
                Booking.resource_id == resource_id,
                Booking.status.in_(ACTIVE_STATUSES),
                Booking.starts_at < end,
                Booking.ends_at > start,
            )
            .order_by(Booking.starts_at)
        )

        return list(result.all())

    async def create(self, **values):
        booking = Booking(**values)
        self.session.add(booking)
        await self.session.flush()
        return booking

    async def list_page(
        self,
        *,
        user_id,
        resource_id,
        status,
        start,
        end,
        sort,
        limit,
        offset,
    ):
        filters = [Booking.user_id == user_id]

        if resource_id is not None:
            filters.append(Booking.resource_id == resource_id)

        if status is not None:
            filters.append(Booking.status == status)

        if start is not None:
            filters.append(Booking.starts_at >= start)

        if end is not None:
            filters.append(Booking.starts_at < end)

        total = await self.session.scalar(
            select(func.count()).select_from(Booking).where(*filters)
        )

        if offset >= total:
            return [], total

        column = {
            "starts_at": Booking.starts_at,
            "created_at": Booking.created_at,
        }[sort.lstrip("-")]

        order = column.desc() if sort.startswith("-") else column.asc()

        result = await self.session.scalars(
            select(Booking)
            .where(*filters)
            .order_by(order, Booking.id)
            .limit(limit)
            .offset(offset)
        )

        return list(result.all()), total
