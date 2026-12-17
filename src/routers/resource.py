from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from src.core.config import get_settings
from src.core.dependencies import (
    CurrentAdminDep,
    CurrentUserDep,
    ResourceServiceDep,
)
from src.schemas.error import ErrorResponse
from src.schemas.resource import (
    CreateResourceRequest,
    ResourceListResponse,
    ResourceResponse,
)
from src.services.resource import (
    DEFAULT_PAGE_LIMIT,
    MAX_BIGINT,
)

router = APIRouter(
    prefix="/resources",
    tags=["resources"],
)


@router.get(
    "",
    response_model=ResourceListResponse,
    status_code=200,
    operation_id="listResources",
    summary="Список переговорок",
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Ошибка аутентификации",
        },
        422: {
            "model": ErrorResponse,
            "description": "Ошибка валидации",
        },
    },
)
async def list_resources(
    service: ResourceServiceDep,
    user: CurrentUserDep,
    limit: Annotated[
        int,
        Query(
            ge=1,
            description=("Размер страницы. Значения больше 100 приводятся к 100."),
            json_schema_extra={"maximum": 100},
        ),
    ] = DEFAULT_PAGE_LIMIT,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    is_active: Annotated[
        bool | None,
        Query(
            description="Фильтр по признаку активности",
        ),
    ] = None,
) -> ResourceListResponse:
    return await service.list_resources(
        limit=limit,
        offset=offset,
        is_active=is_active,
    )


@router.post(
    "",
    response_model=ResourceResponse,
    status_code=201,
    operation_id="createResource",
    summary="Создать переговорку",
    description="Доступно только администратору.",
    responses={
        201: {
            "description": "Переговорка создана",
            "headers": {
                "Location": {
                    "description": ("URL созданной переговорки"),
                    "schema": {
                        "type": "string",
                        "format": "uri-reference",
                    },
                },
            },
        },
        401: {
            "model": ErrorResponse,
            "description": "Ошибка аутентификации",
        },
        403: {
            "model": ErrorResponse,
            "description": "Недостаточно прав",
        },
        422: {
            "model": ErrorResponse,
            "description": "Ошибка валидации",
        },
    },
)
async def create_resource(
    payload: CreateResourceRequest,
    response: Response,
    service: ResourceServiceDep,
    user: CurrentAdminDep,
) -> ResourceResponse:
    resource = await service.create_resource(
        payload=payload,
        user=user,
    )

    settings = get_settings()

    response.headers["Location"] = f"{settings.api_prefix}/resources/{resource.id}"

    return resource


@router.get(
    "/{resource_id}",
    response_model=ResourceResponse,
    status_code=200,
    operation_id="getResource",
    summary="Получить переговорку",
    responses={
        401: {
            "model": ErrorResponse,
            "description": "Ошибка аутентификации",
        },
        404: {
            "model": ErrorResponse,
            "description": "Переговорка не найдена",
        },
        422: {
            "model": ErrorResponse,
            "description": "Ошибка валидации",
        },
    },
)
async def get_resource(
    resource_id: Annotated[
        int,
        Path(
            ge=1,
            le=MAX_BIGINT,
        ),
    ],
    service: ResourceServiceDep,
    user: CurrentUserDep,
) -> ResourceResponse:
    return await service.get_resource(
        resource_id=resource_id,
    )
