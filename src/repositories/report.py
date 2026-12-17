from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.booking import Booking
from src.models.report import UtilizationReport


class ReportRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, report_id: int):
        return await self.session.get(UtilizationReport, report_id)

    async def bookings(self, resource_id, start, end):
        result = await self.session.scalars(
            select(Booking).where(
                Booking.resource_id == resource_id,
                Booking.starts_at < end,
                Booking.ends_at > start,
                Booking.status.in_(("pending", "confirmed")),
            )
        )
        return list(result.all())

    async def create(self, **values):
        report = UtilizationReport(**values)
        self.session.add(report)
        await self.session.flush()
        return report
