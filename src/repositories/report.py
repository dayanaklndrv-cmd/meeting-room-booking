from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.booking import Booking
from src.models.report import UtilizationReport


class ReportRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, report_id: int):
        return await self.session.get(UtilizationReport, report_id)

    async def occupancy(self, resource_id, start, end):
        confirmed = Booking.status == "confirmed"
        clipped = func.least(Booking.ends_at, end) - func.greatest(
            Booking.starts_at, start
        )
        statement = select(
            func.count().filter(Booking.status == "pending"),
            func.count().filter(confirmed),
            func.coalesce(func.sum(extract("epoch", clipped)).filter(confirmed), 0),
        ).where(
            Booking.resource_id == resource_id,
            Booking.starts_at < end,
            Booking.ends_at > start,
            Booking.status.in_(("pending", "confirmed")),
        )
        result = await self.session.execute(statement)
        return result.one()

    async def create(self, **values):
        report = UtilizationReport(**values)
        self.session.add(report)
        await self.session.flush()
        return report
