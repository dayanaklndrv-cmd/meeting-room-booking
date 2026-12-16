from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User, UserRole


class UserRepository:
    """Repository for user persistence operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: int) -> User | None:
        """Find a user by primary key."""
        return await self.session.get(User, user_id)

    async def get_by_username(
        self,
        username: str,
    ) -> User | None:
        """Find a user by unique username."""
        statement = select(User).where(User.username == username)

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        username: str,
        password_hash: str,
        role: UserRole = UserRole.EMPLOYEE,
    ) -> User:
        """Add a new user to the current transaction."""
        user = User(
            username=username,
            password_hash=password_hash,
            role=role.value,
        )

        self.session.add(user)

        await self.session.flush()

        return user
