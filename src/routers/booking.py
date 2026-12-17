from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Path, Query, Response
from pydantic import AwareDatetime

from src.core.dependencies import (
    BookingServiceDep,
    CurrentUserDep,
)
from src.models.booking import BookingStatus
from src.schemas.booking import (
    AvailabilityResponse,
    BookingListResponse,
    BookingResponse,
    CreateBookingRequest,
)
from src.schemas.error import ErrorResponse

router = APIRouter(prefix="/bookings", tags=["bookings"])
availability_router = APIRouter(tags=["resources"])

BookingId = Annotated[int, Path(ge=1, le=2**63 - 1)]

ERRORS = {code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422)}


@router.post(
    "",
    status_code=201,
    response_model=BookingResponse,
    operation_id="createBooking",
    responses={
        **ERRORS,
        201: {
            "headers": {
                "Location": {
                    "schema": {
                        "type": "string",
                        "format": "uri-reference",
                    }
                }
            }
        },
    },
)
async def create_booking(
    payload: CreateBookingRequest,
    response: Response,
    user: CurrentUserDep,
    service: BookingServiceDep,
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
):
    booking, location = await service.create(payload, user.id, key)

    response.headers["Location"] = location
    return booking


@router.get(
    "",
    response_model=BookingListResponse,
    operation_id="listBookings",
    responses=ERRORS,
)
async def list_bookings(
    user: CurrentUserDep,
    service: BookingServiceDep,
    limit: Annotated[int, Query(ge=1, json_schema_extra={"maximum": 100})] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    resource_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    status: BookingStatus | None = None,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    sort: str = "starts_at",
):
    return await service.list_bookings(
        user_id=user.id,
        resource_id=resource_id,
        status=status,
        start=start,
        end=end,
        sort=sort,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    operation_id="getBooking",
    responses=ERRORS,
)
async def get_booking(
    booking_id: BookingId,
    user: CurrentUserDep,
    service: BookingServiceDep,
):
    return await service.get(booking_id, user.id)


@router.post(
    "/{booking_id}/confirm",
    response_model=BookingResponse,
    operation_id="confirmBooking",
    responses=ERRORS,
)
async def confirm_booking(
    booking_id: BookingId,
    user: CurrentUserDep,
    service: BookingServiceDep,
):
    return await service.transition(booking_id, user.id, "confirmed")


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    operation_id="cancelBooking",
    responses=ERRORS,
)
async def cancel_booking(
    booking_id: BookingId,
    user: CurrentUserDep,
    service: BookingServiceDep,
):
    return await service.transition(booking_id, user.id, "cancelled")


@availability_router.get(
    "/resources/{resource_id}/availability",
    response_model=AvailabilityResponse,
    operation_id="getResourceAvailability",
    responses=ERRORS,
)
async def get_availability(
    resource_id: Annotated[int, Path(ge=1, le=2**63 - 1)],
    day: Annotated[date, Query(alias="date")],
    user: CurrentUserDep,
    service: BookingServiceDep,
):
    return await service.availability(resource_id, day)
