from pydantic import BaseModel


class ErrorDetailResponse(BaseModel):
    field: str
    issue: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetailResponse]
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
