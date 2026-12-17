import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import inspect, text

from src.core.dependencies import (
    CurrentUserDep,
    ResourceServiceDep,
)
from src.core.lifespan import lifespan
from src.core.security import create_access_token
from src.db.session import engine, session_factory
from src.repositories.user import UserRepository


@pytest.mark.asyncio
async def test_auth_connection_released_before_business_operation():
    app = FastAPI()

    @app.get("/test-connection")
    async def check_connection(
        user: CurrentUserDep,
        service: ResourceServiceDep,
    ):
        assert inspect(user).detached

        assert engine.pool.checkedout() == 0

        assert not service.session.in_transaction()

        assert service.repository.session is service.session

        async with service.session.begin():
            result = await service.session.execute(text("SELECT 1"))

            assert result.scalar_one() == 1

            assert engine.pool.checkedout() == 1

        assert engine.pool.checkedout() == 0

        return {
            "username": user.username,
            "role": user.role,
            "connection_released": True,
        }

    async with lifespan(app):
        async with session_factory() as session:
            repository = UserRepository(session)

            alice = await repository.get_by_username("alice")

            assert alice is not None

            token = create_access_token(alice.id)

        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            response = await client.get(
                "/test-connection",
                headers={
                    "Authorization": f"Bearer {token}",
                },
            )

        assert response.status_code == 200

        assert response.json() == {
            "username": "alice",
            "role": "employee",
            "connection_released": True,
        }
