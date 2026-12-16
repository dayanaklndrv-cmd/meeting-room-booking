from typing import Annotated

import httpx
import pytest
from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.dependencies import get_auth_session
from src.core.lifespan import lifespan
from src.db.session import get_session


@pytest.mark.asyncio
async def test_auth_and_business_sessions_are_independent():
    app = FastAPI()

    @app.get("/test-sessions")
    async def check_sessions(
        auth_session: Annotated[
            AsyncSession,
            Depends(get_auth_session),
        ],
        business_session: Annotated[
            AsyncSession,
            Depends(get_session),
        ],
    ):
        await auth_session.execute(text("SELECT 1"))

        assert auth_session.in_transaction()
        assert not business_session.in_transaction()
        assert auth_session is not business_session

        async with business_session.begin():
            result = await business_session.execute(text("SELECT 1"))

            assert result.scalar_one() == 1

        return {"independent": True}

    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            response = await client.get("/test-sessions")

    assert response.status_code == 200
    assert response.json() == {"independent": True}
