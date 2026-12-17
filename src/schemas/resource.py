from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.pagination import Pagination


class CreateResourceRequest(BaseModel):
    model_config = ConfigDict(
        extra="ignore",
        hide_input_in_errors=True,
    )

    name: str = Field(
        min_length=1,
        max_length=120,
        strict=True,
    )

    capacity: int = Field(
        ge=1,
        le=500,
        strict=True,
    )

    is_active: bool = Field(
        default=True,
        strict=True,
    )


class ResourceResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    name: str
    capacity: int
    is_active: bool
    created_at: datetime


class ResourceListResponse(BaseModel):
    data: list[ResourceResponse]
    pagination: Pagination
