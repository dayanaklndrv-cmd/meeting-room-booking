from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import (
    DomainValidationError,
    ErrorDetail,
    NotFoundError,
)
from src.models.user import User
from src.repositories.resource import ResourceRepository
from src.schemas.pagination import Pagination
from src.schemas.resource import (
    CreateResourceRequest,
    ResourceListResponse,
    ResourceResponse,
)
from src.services.auth import AuthService

DEFAULT_PAGE_LIMIT = 20
MAX_PAGE_LIMIT = 100
MAX_BIGINT = 2**63 - 1


class ResourceService:
    def __init__(
        self,
        session: AsyncSession,
        repository: ResourceRepository,
    ) -> None:
        self.session = session
        self.repository = repository

    async def get_resource(
        self,
        resource_id: int,
    ) -> ResourceResponse:
        if not 1 <= resource_id <= MAX_BIGINT:
            raise DomainValidationError(
                "Некорректный идентификатор переговорной",
                details=[
                    ErrorDetail(
                        field="resource_id",
                        issue="format",
                        message="Ожидается положительный int64",
                    )
                ],
            )

        resource = await self.repository.get_by_id(resource_id)

        if resource is None:
            raise NotFoundError("Переговорная комната не найдена")

        return ResourceResponse.model_validate(resource)

    async def create_resource(
        self,
        payload: CreateResourceRequest,
        user: User,
    ) -> ResourceResponse:
        AuthService.require_admin(user)

        async with self.session.begin():
            resource = await self.repository.create(
                name=payload.name,
                capacity=payload.capacity,
                is_active=payload.is_active,
            )

            response = ResourceResponse.model_validate(resource)

        return response

    async def list_resources(
        self,
        *,
        limit: int = DEFAULT_PAGE_LIMIT,
        offset: int = 0,
        is_active: bool | None = None,
    ) -> ResourceListResponse:
        details: list[ErrorDetail] = []

        if limit < 1:
            details.append(
                ErrorDetail(
                    field="limit",
                    issue="minimum",
                    message="Минимальное значение — 1",
                )
            )

        if offset < 0:
            details.append(
                ErrorDetail(
                    field="offset",
                    issue="minimum",
                    message="Минимальное значение — 0",
                )
            )

        if details:
            raise DomainValidationError(
                "Некорректные параметры пагинации",
                details=details,
            )

        effective_limit = min(
            limit,
            MAX_PAGE_LIMIT,
        )

        total = await self.repository.count_resources(
            is_active=is_active,
        )

        if offset >= total:
            resources = []
        else:
            resources = await self.repository.list_resources(
                limit=effective_limit,
                offset=offset,
                is_active=is_active,
            )

        return ResourceListResponse(
            data=[ResourceResponse.model_validate(resource) for resource in resources],
            pagination=Pagination(
                total=total,
                limit=effective_limit,
                offset=offset,
                has_more=(offset + effective_limit < total),
            ),
        )
