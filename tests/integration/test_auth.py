import httpx
import pytest

from src.core.security import decode_access_token

TOKEN_PATH = "/api/v1/auth/token"

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("alice", "alice-secret"),
        ("bob", "bob-secret"),
        ("admin", "admin-secret"),
    ],
)
async def test_successful_authentication(
    api_client: httpx.AsyncClient,
    username: str,
    password: str,
):
    response = await api_client.post(
        TOKEN_PATH,
        json={
            "username": username,
            "password": password,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert set(body) == {
        "access_token",
        "token_type",
    }

    assert body["token_type"] == "bearer"
    assert decode_access_token(body["access_token"]) > 0


async def test_wrong_password(
    api_client: httpx.AsyncClient,
):
    response = await api_client.post(
        TOKEN_PATH,
        json={
            "username": "alice",
            "password": "wrong-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_unknown_user(
    api_client: httpx.AsyncClient,
):
    response = await api_client.post(
        TOKEN_PATH,
        json={
            "username": "unknown-test-user",
            "password": "wrong-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


async def test_authentication_errors_are_identical(
    api_client: httpx.AsyncClient,
):
    wrong_password = await api_client.post(
        TOKEN_PATH,
        json={
            "username": "alice",
            "password": "wrong-password",
        },
    )

    unknown_user = await api_client.post(
        TOKEN_PATH,
        json={
            "username": "unknown-test-user",
            "password": "wrong-password",
        },
    )

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401

    first_error = wrong_password.json()["error"]
    second_error = unknown_user.json()["error"]

    assert first_error["code"] == second_error["code"]
    assert first_error["message"] == second_error["message"]
    assert first_error["details"] == second_error["details"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"username": "alice"},
        {"password": "secret"},
        {"username": "", "password": "secret"},
        {"username": "alice", "password": ""},
        {"username": "a" * 65, "password": "secret"},
        {"username": "alice", "password": "a" * 129},
        {"username": 123, "password": "secret"},
        {"username": "alice", "password": 123},
    ],
)
async def test_invalid_credentials_payload(
    api_client: httpx.AsyncClient,
    payload: dict,
):
    response = await api_client.post(
        TOKEN_PATH,
        json=payload,
    )

    assert response.status_code == 422

    error = response.json()["error"]

    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"]
    assert error["request_id"]

    assert response.headers["X-Request-ID"] == error["request_id"]


async def test_extra_identity_fields_are_ignored(
    api_client: httpx.AsyncClient,
):
    credentials = {
        "username": "alice",
        "password": "alice-secret",
    }

    original = await api_client.post(
        TOKEN_PATH,
        json=credentials,
    )

    modified = await api_client.post(
        TOKEN_PATH,
        json={
            **credentials,
            "user_id": 999,
            "role": "admin",
        },
    )

    assert original.status_code == 200
    assert modified.status_code == 200

    original_id = decode_access_token(original.json()["access_token"])

    modified_id = decode_access_token(modified.json()["access_token"])

    assert original_id == modified_id


async def test_users_have_distinct_identities(
    api_client: httpx.AsyncClient,
):
    identities = set()

    for username in ("alice", "bob", "admin"):
        response = await api_client.post(
            TOKEN_PATH,
            json={
                "username": username,
                "password": f"{username}-secret",
            },
        )

        assert response.status_code == 200

        identities.add(decode_access_token(response.json()["access_token"]))

    assert len(identities) == 3


async def test_error_does_not_expose_password(
    api_client: httpx.AsyncClient,
):
    password = "private-test-value"

    response = await api_client.post(
        TOKEN_PATH,
        json={
            "username": "alice",
            "password": password,
        },
    )

    assert response.status_code == 401
    assert password not in response.text
    assert "password_hash" not in response.text
    assert "Traceback" not in response.text


async def test_token_openapi_contract(
    api_client: httpx.AsyncClient,
):
    response = await api_client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()
    assert schema["servers"][0]["url"].endswith("/api/v1")
    operation = schema["paths"]["/auth/token"]["post"]

    assert operation["operationId"] == "issueToken"

    assert {"200", "401", "422"}.issubset(operation["responses"])

    assert not operation.get("security")


async def test_unique_error_request_ids(
    api_client: httpx.AsyncClient,
):
    first = await api_client.post(
        TOKEN_PATH,
        json={},
    )

    second = await api_client.post(
        TOKEN_PATH,
        json={},
    )

    assert first.status_code == 422
    assert second.status_code == 422

    assert first.json()["error"]["request_id"] != second.json()["error"]["request_id"]
