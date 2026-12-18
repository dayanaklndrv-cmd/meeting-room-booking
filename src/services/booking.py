import hashlib
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.exceptions import (
    BookingLimitReachedError,
    DomainValidationError,
    ErrorDetail,
    ForbiddenError,
    IdempotencyMismatchError,
    InvalidRequestError,
    InvalidStateError,
    NonWorkingDayError,
    NotFoundError,
    ResourceInactiveError,
    SlotTakenError,
)
from src.integrations.calendar import CalendarClient
from src.repositories.booking import BookingRepository
from src.repositories.resource import ResourceRepository
from src.schemas.booking import (
    AvailabilityResponse,
    AvailabilitySlot,
    BookingListResponse,
    BookingResponse,
    CreateBookingRequest,
)
from src.schemas.pagination import Pagination

MSK = ZoneInfo("Europe/Moscow")


class BookingService:
    def __init__(
        self,
        session: AsyncSession,
        calendar: CalendarClient,
    ) -> None:
        self.session = session
        self.calendar = calendar
        self.repository = BookingRepository(session)
        self.resources = ResourceRepository(session)

    @staticmethod
    def validation_error(field: str, message: str):
        return DomainValidationError(
            message,
            details=[
                ErrorDetail(
                    field=field,
                    issue="business_rule",
                    message=message,
                )
            ],
        )

    @staticmethod
    def validate_interval(payload: CreateBookingRequest):
        start = payload.starts_at.astimezone(MSK)
        end = payload.ends_at.astimezone(MSK)

        if start <= datetime.now(UTC):
            raise BookingService.validation_error(
                "starts_at", "Начало брони должно быть в будущем"
            )

        duration = end - start

        if not timedelta(minutes=15) <= duration <= timedelta(hours=8):
            raise BookingService.validation_error(
                "ends_at", "Длительность должна быть от 15 минут до 8 часов"
            )

        if start.minute % 15 or start.second or start.microsecond:
            raise BookingService.validation_error(
                "starts_at", "Начало должно быть кратно 15 минутам"
            )

    @staticmethod
    def request_hash(payload: CreateBookingRequest):
        normalized = payload.model_copy(
            update={
                "starts_at": payload.starts_at.astimezone(UTC),
                "ends_at": payload.ends_at.astimezone(UTC),
            }
        )

        return hashlib.sha256(normalized.model_dump_json().encode()).hexdigest()

    async def create(
        self,
        payload: CreateBookingRequest,
        user_id: int,
        key: UUID,
    ):
        digest = self.request_hash(payload)

        # Повтор запроса должен работать даже после изменения брони.
        async with self.session.begin():
            existing = await self.repository.get_idempotency(user_id, key)

            if existing is not None:
                if existing.request_hash != digest:
                    raise IdempotencyMismatchError()

                return (
                    BookingResponse.model_validate(existing.response_body),
                    existing.response_location,
                )

        self.validate_interval(payload)

        start_day = payload.starts_at.astimezone(MSK).date()
        last_day = (payload.ends_at.astimezone(MSK) - timedelta(microseconds=1)).date()

        stale = False
        day = start_day

        while day <= last_day:
            working, day_stale = await self.calendar.is_working_day(day)

            if not working:
                raise NonWorkingDayError()

            stale = stale or day_stale
            if day == last_day:
                break
            day += timedelta(days=1)

        try:
            async with self.session.begin():
                await self.repository.lock_user(user_id)

                existing = await self.repository.get_idempotency(user_id, key)

                if existing is not None:
                    if existing.request_hash != digest:
                        raise IdempotencyMismatchError()

                    return (
                        BookingResponse.model_validate(existing.response_body),
                        existing.response_location,
                    )

                # Время могло пройти во время внешнего вызова или ожидания блокировки.
                self.validate_interval(payload)
                now = datetime.now(UTC)
                cutoff = now - timedelta(
                    seconds=get_settings().booking_expiration_seconds
                )

                await self.repository.expire(cutoff)

                # Serialize competing service writes to the same room. The DB
                # exclusion constraint remains the independent integrity guarantee.
                resource = await self.resources.get_by_id(
                    payload.resource_id, lock=True
                )

                if resource is None:
                    raise NotFoundError()

                if not resource.is_active:
                    raise ResourceInactiveError()

                occupied = await self.repository.overlapping(
                    payload.resource_id,
                    payload.starts_at,
                    payload.ends_at,
                )

                if occupied:
                    raise SlotTakenError()

                if await self.repository.count_active(user_id, now) >= 5:
                    raise BookingLimitReachedError()

                self.validate_interval(payload)
                booking = await self.repository.create(
                    **payload.model_dump(),
                    user_id=user_id,
                    status="pending",
                    calendar_data_stale=stale,
                )

                response = BookingResponse.model_validate(booking)

                location = f"{get_settings().api_prefix}/bookings/{booking.id}"

                await self.repository.save_idempotency(
                    user_id=user_id,
                    key=key,
                    booking_id=booking.id,
                    request_hash=digest,
                    response_body=response.model_dump(mode="json"),
                    response_status=201,
                    response_location=location,
                )

            return response, location

        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) == "23P01":
                raise SlotTakenError() from error
            raise

    async def get(self, booking_id: int, user_id: int):
        booking = await self.repository.get(booking_id)

        if booking is None:
            raise NotFoundError()

        if booking.user_id != user_id:
            raise ForbiddenError()

        return BookingResponse.model_validate(booking)

    async def transition(self, booking_id: int, user_id: int, target: str):
        expired = False

        async with self.session.begin():
            booking = await self.repository.get(booking_id, lock=True)

            if booking is None:
                raise NotFoundError()

            if booking.user_id != user_id:
                raise ForbiddenError()

            cutoff = datetime.now(UTC) - timedelta(
                seconds=get_settings().booking_expiration_seconds
            )

            if booking.status == "pending" and booking.created_at <= cutoff:
                booking.status = "cancelled"
                expired = True

            elif target == "confirmed":
                if booking.status != "pending":
                    raise InvalidStateError()

                booking.status = "confirmed"

            elif target == "cancelled":
                if booking.status not in ("pending", "confirmed"):
                    raise InvalidStateError()

                booking.status = "cancelled"

            await self.session.flush()
            response = BookingResponse.model_validate(booking)

        if expired:
            raise InvalidStateError("Срок подтверждения брони истёк")

        return response

    async def list_bookings(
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
        if sort not in (
            "starts_at",
            "-starts_at",
            "created_at",
            "-created_at",
        ):
            raise InvalidRequestError("Недопустимая сортировка")

        limit = min(limit, 100)

        bookings, total = await self.repository.list_page(
            user_id=user_id,
            resource_id=resource_id,
            status=status,
            start=start,
            end=end,
            sort=sort,
            limit=limit,
            offset=offset,
        )

        return BookingListResponse(
            data=[BookingResponse.model_validate(item) for item in bookings],
            pagination=Pagination(
                total=total,
                limit=limit,
                offset=offset,
                has_more=offset + limit < total,
            ),
        )

    async def availability(self, resource_id: int, day: date):
        resource = await self.resources.get_by_id(resource_id)

        if resource is None:
            raise NotFoundError()

        if not resource.is_active:
            return AvailabilityResponse(resource_id=resource_id, date=day, slots=[])

        if day == date.max:
            raise self.validation_error("date", "Невозможно вычислить конец суток")

        start = datetime.combine(day, time.min, tzinfo=MSK)
        end = start + timedelta(days=1)

        occupied = await self.repository.overlapping(resource_id, start, end)

        slots = []
        cursor = start

        for booking in occupied:
            if booking.starts_at > cursor:
                slots.append(
                    AvailabilitySlot(
                        starts_at=cursor,
                        ends_at=min(booking.starts_at, end),
                    )
                )

            cursor = max(cursor, booking.ends_at)

        if cursor < end:
            slots.append(AvailabilitySlot(starts_at=cursor, ends_at=end))

        return AvailabilityResponse(
            resource_id=resource_id,
            date=day,
            slots=slots,
        )
