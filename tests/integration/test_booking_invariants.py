import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from src.core.security import create_access_token
from src.db.session import session_factory
from src.main import app
from src.models.booking import Booking
from src.models.idempotency import IdempotencyKey
from src.models.resource import Resource
from src.models.user import User
from src.services.expiration import expire_pending_bookings

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def booking_context(api_client, monkeypatch):
    # Own short-lived users: tests never consume the demo users' quota.
    async with session_factory() as session, session.begin():
        source = await session.scalar(select(User).where(User.username == "alice"))
        users = [
            User(username=f"quota-{uuid4().hex}", password_hash=source.password_hash)
            for _ in range(2)
        ]
        rooms = [
            Resource(name=f"invariant-{uuid4().hex}", capacity=4) for _ in range(6)
        ]
        session.add_all(users + rooms)
        await session.flush()
        ids = [user.id for user in users]
        resource_ids = [room.id for room in rooms]

    class WorkingCalendar:
        async def is_working_day(self, day):
            return True, False

    monkeypatch.setattr(app.state, "calendar", WorkingCalendar())
    start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) + timedelta(
        days=7
    )

    def payload(room_id):
        return {
            "resource_id": room_id,
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1)).isoformat(),
        }

    def headers(user_index):
        return {
            "Authorization": f"Bearer {create_access_token(ids[user_index])}",
            "Idempotency-Key": str(uuid4()),
        }

    try:
        yield ids, resource_ids, payload, headers, start
    finally:
        async with session_factory() as session, session.begin():
            await session.execute(
                delete(IdempotencyKey).where(IdempotencyKey.user_id.in_(ids))
            )
            await session.execute(delete(Booking).where(Booking.user_id.in_(ids)))
            await session.execute(delete(Resource).where(Resource.id.in_(resource_ids)))
            await session.execute(delete(User).where(User.id.in_(ids)))


async def test_active_limit_is_global_across_rooms(api_client, booking_context):
    _, rooms, payload, headers, _ = booking_context
    for room in rooms[:5]:
        response = await api_client.post(
            "/api/v1/bookings", json=payload(room), headers=headers(0)
        )
        assert response.status_code == 201, response.text

    sixth = await api_client.post(
        "/api/v1/bookings", json=payload(rooms[5]), headers=headers(0)
    )
    assert sixth.status_code == 409
    assert sixth.json()["error"]["code"] == "BOOKING_LIMIT_REACHED"


@pytest.mark.parametrize("request_count", [2, 100])
async def test_same_slot_different_users_race(
    api_client, booking_context, request_count
):
    _, rooms, payload, headers, _ = booking_context
    results = await asyncio.gather(
        *(
            api_client.post(
                "/api/v1/bookings", json=payload(rooms[0]), headers=headers(i % 2)
            )
            for i in range(request_count)
        )
    )
    assert sorted(response.status_code for response in results) == [201] + [409] * (
        request_count - 1
    )
    assert (
        next(r for r in results if r.status_code == 409).json()["error"]["code"]
        == "SLOT_TAKEN"
    )


async def test_exclusion_constraint_rejects_direct_insert(booking_context):
    users, rooms, _, _, start = booking_context

    def booking(user_id):
        return Booking(
            user_id=user_id,
            resource_id=rooms[0],
            starts_at=start,
            ends_at=start + timedelta(hours=1),
            status="pending",
        )

    async with session_factory() as session, session.begin():
        session.add(booking(users[0]))

    with pytest.raises(IntegrityError) as exc:
        async with session_factory() as session, session.begin():
            session.add(booking(users[1]))
            await session.flush()

    assert exc.value.orig.sqlstate == "23P01"


async def test_idempotent_replay_after_cancel(api_client, booking_context):
    _, rooms, payload, headers, _ = booking_context
    auth = headers(0)
    created = await api_client.post(
        "/api/v1/bookings", json=payload(rooms[0]), headers=auth
    )
    assert created.status_code == 201, created.text
    cancelled = await api_client.post(
        created.headers["Location"] + "/cancel", headers=auth
    )
    assert cancelled.status_code == 200
    replay = await api_client.post(
        "/api/v1/bookings", json=payload(rooms[0]), headers=auth
    )
    assert replay.status_code == 201
    assert replay.json() == created.json()
    assert replay.headers["Location"] == created.headers["Location"]


async def test_expiration_releases_slot_but_leaves_confirmed(booking_context):
    users, rooms, _, _, start = booking_context

    async with session_factory() as session, session.begin():
        old = datetime.now(UTC) - timedelta(minutes=20)
        for room, status in zip(rooms[:2], ["pending", "confirmed"], strict=True):
            session.add(
                Booking(
                    user_id=users[0],
                    resource_id=room,
                    starts_at=start,
                    ends_at=start + timedelta(hours=1),
                    created_at=old,
                    status=status,
                )
            )

    await expire_pending_bookings()

    async with session_factory() as session:
        result = await session.execute(
            select(Booking.resource_id, Booking.status).where(
                Booking.user_id == users[0]
            )
        )
        states = dict(result.all())
    assert states == {rooms[0]: "cancelled", rooms[1]: "confirmed"}


async def test_real_booking_responses_match_static_contract(
    api_client, booking_context
):
    from tests.contract_helpers import assert_response_schema

    _, rooms, payload, headers, start = booking_context
    auth = headers(0)
    created = await api_client.post(
        "/api/v1/bookings", json=payload(rooms[0]), headers=auth
    )
    assert created.status_code == 201, created.text
    assert_response_schema(created, "/bookings", "post")
    booking_path = created.headers["Location"]
    assert booking_path == f"/api/v1/bookings/{created.json()['id']}"

    for response, path, method in [
        (
            await api_client.get(booking_path, headers=auth),
            "/bookings/{booking_id}",
            "get",
        ),
        (
            await api_client.get("/api/v1/bookings", headers=auth),
            "/bookings",
            "get",
        ),
        (
            await api_client.get(
                f"/api/v1/resources/{rooms[0]}/availability",
                params={"date": start.date().isoformat()},
                headers=auth,
            ),
            "/resources/{resource_id}/availability",
            "get",
        ),
    ]:
        assert response.status_code == 200, response.text
        assert_response_schema(response, path, method)

    other = await api_client.get(booking_path, headers=headers(1))
    assert other.status_code == 403
    assert_response_schema(other, "/bookings/{booking_id}", "get")
    confirmed = await api_client.post(booking_path + "/confirm", headers=auth)
    assert confirmed.status_code == 200
    assert_response_schema(confirmed, "/bookings/{booking_id}/confirm", "post")
    cancelled = await api_client.post(booking_path + "/cancel", headers=auth)
    assert cancelled.status_code == 200
    assert_response_schema(cancelled, "/bookings/{booking_id}/cancel", "post")


async def test_concurrent_quota_across_distinct_rooms(api_client, booking_context):
    _, rooms, payload, headers, _ = booking_context
    responses = await asyncio.gather(
        *(
            api_client.post("/api/v1/bookings", json=payload(room), headers=headers(0))
            for room in rooms
        )
    )
    assert sorted(response.status_code for response in responses) == [201] * 5 + [409]
    assert (
        next(r for r in responses if r.status_code == 409).json()["error"]["code"]
        == "BOOKING_LIMIT_REACHED"
    )
