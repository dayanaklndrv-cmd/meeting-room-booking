from datetime import date, datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from src.models.booking import BookingStatus
from src.schemas.pagination import Pagination


class CreateBookingRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        hide_input_in_errors=True,
    )

    resource_id: int = Field(ge=1, le=2**63 - 1, strict=True)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    comment: str | None = Field(default=None, max_length=500)


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    user_id: int
    starts_at: datetime
    ends_at: datetime
    status: BookingStatus
    comment: str | None
    created_at: datetime
    calendar_data_stale: bool = False


class BookingListResponse(BaseModel):
    data: list[BookingResponse]
    pagination: Pagination


class AvailabilitySlot(BaseModel):
    starts_at: datetime
    ends_at: datetime


class AvailabilityResponse(BaseModel):
    resource_id: int
    date: date
    slots: list[AvailabilitySlot]
