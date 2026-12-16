from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import UnauthorizedError
from src.db.session import session_factory
from src.models.user import User
from src.repositories.user import UserRepository
from src.services.auth import AuthService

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
    service: AuthServiceDep,
) -> User:
    if credentials is None:
        raise UnauthorizedError("Необходим токен доступа")

    return await service.get_current_user(credentials.credentials)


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
