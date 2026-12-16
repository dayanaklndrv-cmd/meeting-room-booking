import jwt

from src.core.exceptions import (
    ForbiddenError,
    UnauthorizedError,
)
from src.core.security import (
    create_access_token,
    decode_access_token,
    verify_password,
)
from src.models.user import User, UserRole
from src.repositories.user import UserRepository


class AuthService:
    """Authentication and authorization business logic."""

    def __init__(
        self,
        user_repository: UserRepository,
        dummy_password_hash: str,
    ) -> None:
        self.user_repository = user_repository
        self.dummy_password_hash = dummy_password_hash

    async def authenticate(
        self,
        username: str,
        password: str,
    ) -> str:
        """Authenticate a user and issue an access token."""
        user = await self.user_repository.get_by_username(username)

        password_hash = (
            user.password_hash if user is not None else self.dummy_password_hash
        )

        password_valid = await verify_password(
            password,
            password_hash,
        )

        if user is None or not password_valid:
            raise UnauthorizedError("Неверный логин или пароль")

        return create_access_token(user.id)

    async def get_current_user(
        self,
        token: str,
    ) -> User:
        """Validate a token and retrieve its current user."""
        try:
            user_id = decode_access_token(token)
        except jwt.InvalidTokenError as error:
            raise UnauthorizedError("Недействительный токен доступа") from error

        user = await self.user_repository.get_by_id(user_id)

        if user is None:
            raise UnauthorizedError("Недействительный токен доступа")

        return user

    @staticmethod
    def require_admin(user: User) -> None:
        """Ensure that the user has administrator privileges."""
        if user.role != UserRole.ADMIN.value:
            raise ForbiddenError("Необходимы права администратора")
