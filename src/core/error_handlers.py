import logging
from collections.abc import Sequence
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from src.core.exceptions import DomainError, ErrorDetail
from src.schemas.error import (
    ErrorBody,
    ErrorDetailResponse,
    ErrorResponse,
)

logger = logging.getLogger(__name__)


DOMAIN_ERROR_STATUS = {
    "INVALID_REQUEST": 400,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "SLOT_TAKEN": 409,
    "BOOKING_LIMIT_REACHED": 409,
    "RESOURCE_INACTIVE": 409,
    "NON_WORKING_DAY": 422,
    "IDEMPOTENCY_MISMATCH": 409,
    "INVALID_STATE": 409,
    "VALIDATION_ERROR": 422,
}


HTTP_ERROR_CODES = {
    400: "INVALID_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "INVALID_STATE",
    422: "VALIDATION_ERROR",
}


HTTP_ERROR_MESSAGES = {
    400: "Некорректный запрос",
    401: "Не удалось выполнить аутентификацию",
    403: "Недостаточно прав",
    404: "Объект не найден",
    405: "Метод запроса не поддерживается",
    409: "Конфликт состояния",
    422: "Некорректные данные запроса",
}


VALIDATION_ISSUES = {
    "missing": "required",
    "greater_than": "minimum",
    "greater_than_equal": "minimum",
    "less_than": "maximum",
    "less_than_equal": "maximum",
    "string_too_short": "minimum",
    "string_too_long": "maximum",
    "literal_error": "enum",
    "enum": "enum",
}


def get_request_id(request: Request) -> str:
    request_id = getattr(
        request.state,
        "request_id",
        None,
    )

    if request_id is None:
        request_id = f"req_{uuid4().hex}"
        request.state.request_id = request_id

    return request_id


def build_error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    details: Sequence[ErrorDetail] = (),
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = get_request_id(request)

    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=[
                ErrorDetailResponse(
                    field=detail.field,
                    issue=detail.issue,
                    message=detail.message,
                )
                for detail in details
            ],
            request_id=request_id,
        ),
    )

    response_headers = dict(headers or {})
    response_headers["X-Request-ID"] = request_id

    if status_code == 401:
        response_headers["WWW-Authenticate"] = "Bearer"

    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers=response_headers,
    )


async def domain_error_handler(
    request: Request,
    exc: DomainError,
) -> JSONResponse:
    status_code = DOMAIN_ERROR_STATUS.get(
        exc.code,
        500,
    )

    if status_code == 500:
        return await internal_error_handler(
            request,
            exc,
        )

    return build_error_response(
        request,
        status_code=status_code,
        code=exc.code,
        message=exc.message,
        details=exc.details,
    )


def format_error_field(
    location: Sequence[str | int],
) -> str:
    parts = list(location)

    if parts and parts[0] in {
        "body",
        "query",
        "path",
        "header",
        "cookie",
    }:
        parts.pop(0)

    field = ""

    for part in parts:
        if isinstance(part, int):
            field += f"[{part}]"
        else:
            field += f".{part}" if field else part

    return field


async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    details = []

    for error in exc.errors():
        issue = VALIDATION_ISSUES.get(
            error["type"],
            "format",
        )

        details.append(
            ErrorDetail(
                field=format_error_field(error["loc"]),
                issue=issue,
                message="Недопустимое значение поля",
            )
        )

    return build_error_response(
        request,
        status_code=422,
        code="VALIDATION_ERROR",
        message="Некорректные данные запроса",
        details=details,
    )


async def http_error_handler(
    request: Request,
    exc: HTTPException,
) -> JSONResponse:
    if exc.status_code >= 500:
        return await internal_error_handler(
            request,
            exc,
        )

    return build_error_response(
        request,
        status_code=exc.status_code,
        code=HTTP_ERROR_CODES.get(
            exc.status_code,
            "INVALID_REQUEST",
        ),
        message=HTTP_ERROR_MESSAGES.get(
            exc.status_code,
            "Не удалось выполнить запрос",
        ),
        headers=dict(exc.headers or {}),
    )


async def internal_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    request_id = get_request_id(request)

    logger.error(
        "Internal error: request_id=%s, type=%s",
        request_id,
        type(exc).__name__,
    )

    return build_error_response(
        request,
        status_code=500,
        code="INTERNAL_ERROR",
        message="Внутренняя ошибка сервера",
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        DomainError,
        domain_error_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_error_handler,
    )

    app.add_exception_handler(
        HTTPException,
        http_error_handler,
    )

    app.add_exception_handler(
        Exception,
        internal_error_handler,
    )
