from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import UnauthorizedError
from src.db.session import get_session, session_factory
from src.models.user import User
from src.repositories.resource import ResourceRepository
from src.repositories.user import UserRepository
from src.services.auth import AuthService
from src.services.booking import BookingService
from src.services.report import ReportService
from src.services.resource import ResourceService

bearer_scheme = HTTPBearer(
    scheme_name="bearerAuth",
    description="Токен, полученный в POST /auth/token",
    auto_error=False,
)


async def get_auth_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


async def get_auth_service(
    request: Request,
    session: Annotated[
        AsyncSession,
        Depends(get_auth_session),
    ],
) -> AuthService:
    repository = UserRepository(session)

    return AuthService(
        user_repository=repository,
        dummy_password_hash=(request.app.state.dummy_password_hash),
    )


AuthServiceDep = Annotated[
    AuthService,
    Depends(get_auth_service),
]


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    request: Request,
) -> User:
    if credentials is None:
        raise UnauthorizedError("Необходим токен доступа")

    async with session_factory() as session:
        repository = UserRepository(session)

        service = AuthService(
            user_repository=repository,
            dummy_password_hash=(request.app.state.dummy_password_hash),
        )

        user = await service.get_current_user(credentials.credentials)

    return user


CurrentUserDep = Annotated[
    User,
    Depends(get_current_user),
]


async def get_current_admin(
    user: CurrentUserDep,
) -> User:
    AuthService.require_admin(user)

    return user


CurrentAdminDep = Annotated[
    User,
    Depends(get_current_admin),
]


async def get_resource_service(
    session: Annotated[
        AsyncSession,
        Depends(get_session),
    ],
) -> ResourceService:
    repository = ResourceRepository(session)

    return ResourceService(
        session=session,
        repository=repository,
    )


ResourceServiceDep = Annotated[
    ResourceService,
    Depends(get_resource_service),
]


async def get_booking_service(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    return BookingService(
        session=session,
        calendar=request.app.state.calendar,
    )


BookingServiceDep = Annotated[
    BookingService,
    Depends(get_booking_service),
]


async def get_report_service(
    session: Annotated[AsyncSession, Depends(get_session)],
):
    return ReportService(session)


ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]
