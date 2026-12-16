import asyncio
import logging

from src.core.security import hash_password
from src.db.session import dispose_engine, session_factory
from src.models.user import UserRole
from src.repositories.user import UserRepository

logger = logging.getLogger(__name__)

DEMO_USERS = (
    ("alice", "alice-secret", UserRole.EMPLOYEE),
    ("bob", "bob-secret", UserRole.EMPLOYEE),
    ("admin", "admin-secret", UserRole.ADMIN),
)


async def seed_users() -> None:
    """Create initial demonstration users."""
    created = []
    skipped = []

    async with session_factory() as session:
        repository = UserRepository(session)

        async with session.begin():
            for username, password, role in DEMO_USERS:
                existing_user = await repository.get_by_username(username)

                if existing_user is not None:
                    skipped.append(username)
                    continue

                password_hash = await hash_password(password)

                await repository.create(
                    username=username,
                    password_hash=password_hash,
                    role=role,
                )

                created.append(username)

    for username in created:
        logger.info("Created user: %s", username)

    for username in skipped:
        logger.info("User already exists: %s", username)

    logger.info(
        "Seed completed: created=%d, skipped=%d",
        len(created),
        len(skipped),
    )


async def main() -> None:
    """Run database seeding and release connections."""
    try:
        await seed_users()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    asyncio.run(main())
