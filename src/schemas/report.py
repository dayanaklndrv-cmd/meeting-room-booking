from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class CreateReportRequest(BaseModel):
    resource_id: int = Field(ge=1, le=2**63 - 1)
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    starts_at: datetime
    ends_at: datetime
    occupied_hours: float
    booking_count: int
    created_at: datetime
