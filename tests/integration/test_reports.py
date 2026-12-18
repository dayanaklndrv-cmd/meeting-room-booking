from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import delete, select

from src.db.session import session_factory
from src.models.booking import Booking
from src.models.report import UtilizationReport
from src.models.resource import Resource
from src.models.user import User
from tests.contract_helpers import assert_response_schema

pytestmark = pytest.mark.asyncio
URL = "/api/v1/utilization-reports"


@pytest_asyncio.fixture
async def report_data(api_client):
    async with session_factory() as session, session.begin():
        user_id = await session.scalar(select(User.id).where(User.username == "alice"))
        resource = Resource(
            name=f"report-test-{uuid4().hex}",
            capacity=10,
            is_active=True,
        )
        session.add(resource)
        await session.flush()
        resource_id = resource.id

    start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(
        days=7
    )

    payload = {
        "resource_id": resource_id,
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=4)).isoformat(),
    }

    try:
        yield payload, user_id, start
    finally:
        async with session_factory() as session, session.begin():
            await session.execute(
                delete(UtilizationReport).where(
                    UtilizationReport.resource_id == resource_id
                )
            )
            await session.execute(
                delete(Booking).where(Booking.resource_id == resource_id)
            )
            await session.execute(delete(Resource).where(Resource.id == resource_id))


async def headers(client, username="admin"):
    response = await client.post(
        "/api/v1/auth/token",
        json={
            "username": username,
            "password": f"{username}-secret",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def add_booking(data, status):
    payload, user_id, start = data

    async with session_factory() as session, session.begin():
        session.add(
            Booking(
                resource_id=payload["resource_id"],
                user_id=user_id,
                starts_at=start - timedelta(hours=1),
                ends_at=start + timedelta(hours=2),
                status=status,
                calendar_data_stale=False,
            )
        )


async def test_empty_report(api_client, report_data):
    payload, _, _ = report_data
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 201, response.text
    assert_response_schema(response, "/utilization-reports", "post")
    assert response.json()["occupied_hours"] == 0
    assert response.json()["booking_count"] == 0


async def test_report_persistence(api_client, report_data):
    payload, _, _ = report_data
    auth = await headers(api_client)
    created = await api_client.post(URL, json=payload, headers=auth)
    assert created.status_code == 201
    result = await api_client.get(created.headers["Location"], headers=auth)
    assert result.status_code == 200
    assert result.json() == created.json()
    assert_response_schema(result, "/utilization-reports/{report_id}", "get")


async def test_confirmed_hours_clipped(api_client, report_data):
    await add_booking(report_data, "confirmed")
    payload, _, _ = report_data
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 201, response.text
    assert response.json()["occupied_hours"] == 2
    assert response.json()["booking_count"] == 1


async def test_pending_booking_conflict(api_client, report_data):
    await add_booking(report_data, "pending")
    payload, _, _ = report_data
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "INVALID_STATE"


async def test_cancelled_booking_excluded(api_client, report_data):
    await add_booking(report_data, "cancelled")
    payload, _, _ = report_data
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 201
    assert response.json()["occupied_hours"] == 0


async def test_employee_forbidden(api_client, report_data):
    payload, _, _ = report_data
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client, "alice")
    )
    assert response.status_code == 403


async def test_invalid_period(api_client, report_data):
    payload, _, _ = report_data
    payload["ends_at"] = payload["starts_at"]
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 422


async def test_report_ignores_pending_outside_report_period(api_client, report_data):
    payload, user_id, start = report_data
    async with session_factory() as session, session.begin():
        session.add(
            Booking(
                resource_id=payload["resource_id"],
                user_id=user_id,
                starts_at=start + timedelta(hours=4),
                ends_at=start + timedelta(hours=5),
                status="pending",
            )
        )
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 201, response.text
    assert response.json()["occupied_hours"] == 0
    assert response.json()["booking_count"] == 0


async def test_report_sums_multiple_confirmed_intervals(api_client, report_data):
    payload, user_id, start = report_data
    async with session_factory() as session, session.begin():
        session.add_all(
            [
                Booking(
                    resource_id=payload["resource_id"],
                    user_id=user_id,
                    starts_at=start + timedelta(minutes=offset),
                    ends_at=start + timedelta(minutes=offset + duration),
                    status="confirmed",
                )
                for offset, duration in [(0, 30), (120, 90), (240, 30)]
            ]
        )
    response = await api_client.post(
        URL, json=payload, headers=await headers(api_client)
    )
    assert response.status_code == 201, response.text
    assert response.json()["booking_count"] == 2
    assert response.json()["occupied_hours"] == 2


async def test_report_rejects_invalid_row_at_database_level(report_data):
    from sqlalchemy.exc import IntegrityError

    payload, _, start = report_data
    with pytest.raises(IntegrityError):
        async with session_factory() as session, session.begin():
            session.add(
                UtilizationReport(
                    resource_id=payload["resource_id"],
                    starts_at=start,
                    ends_at=start + timedelta(hours=1),
                    occupied_hours=-1,
                    booking_count=0,
                )
            )
            await session.flush()
