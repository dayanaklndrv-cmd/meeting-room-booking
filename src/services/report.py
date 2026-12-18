from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import (
    DomainValidationError,
    ErrorDetail,
    InvalidStateError,
    NotFoundError,
)
from src.repositories.report import ReportRepository
from src.repositories.resource import ResourceRepository
from src.schemas.report import (
    CreateReportRequest,
    ReportResponse,
)


class ReportService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ReportRepository(session)
        self.resources = ResourceRepository(session)

    async def create(self, payload: CreateReportRequest):
        duration = payload.ends_at - payload.starts_at

        if not timedelta(0) < duration <= timedelta(days=366):
            raise DomainValidationError(
                "Некорректный период отчёта",
                details=[
                    ErrorDetail(
                        field="ends_at",
                        issue="range",
                        message="Период должен быть от 0 до 366 дней",
                    )
                ],
            )

        async with self.session.begin():
            resource = await self.resources.get_by_id(payload.resource_id)

            if resource is None:
                raise NotFoundError()

            pending_count, booking_count, seconds = await self.repository.occupancy(
                payload.resource_id,
                payload.starts_at,
                payload.ends_at,
            )

            if pending_count:
                raise InvalidStateError("В периоде есть неподтверждённые брони")

            report = await self.repository.create(
                **payload.model_dump(),
                occupied_hours=round(float(seconds) / 3600, 6),
                booking_count=booking_count,
            )

            return ReportResponse.model_validate(report)

    async def get(self, report_id: int):
        report = await self.repository.get(report_id)

        if report is None:
            raise NotFoundError("Отчёт не найден")

        return ReportResponse.model_validate(report)
