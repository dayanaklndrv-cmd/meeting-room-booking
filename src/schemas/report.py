from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class CreateReportRequest(BaseModel):
    resource_id: int = Field(ge=1, le=2**63 - 1, strict=True)
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    starts_at: datetime
    ends_at: datetime
    occupied_hours: float = Field(ge=0, le=8784)
    booking_count: int = Field(ge=0)
    created_at: datetime
