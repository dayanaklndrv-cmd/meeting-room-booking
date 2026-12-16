import pytest
from pydantic import ValidationError

from src.schemas.auth import TokenRequest, TokenResponse


def test_valid_token_request():
    request = TokenRequest(
        username="alice",
        password="test-password",
    )

    assert request.username == "alice"
    assert request.password == "test-password"


def test_password_is_hidden_in_repr():
    request = TokenRequest(
        username="alice",
        password="test-password",
    )

    assert "test-password" not in repr(request)
    assert "test-password" not in str(request)


def test_extra_identity_fields_are_ignored():
    request = TokenRequest.model_validate(
        {
            "username": "alice",
            "password": "test-password",
            "role": "admin",
            "user_id": 999,
        }
    )

    assert set(request.model_dump()) == {
        "username",
        "password",
    }


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"username": "alice"},
        {"password": "secret"},
        {"username": "", "password": "secret"},
        {"username": "a" * 65, "password": "secret"},
        {"username": "alice", "password": ""},
        {"username": "alice", "password": "a" * 129},
        {"username": 123, "password": "secret"},
        {"username": "alice", "password": 123},
    ],
)
def test_invalid_token_request(payload):
    with pytest.raises(ValidationError):
        TokenRequest.model_validate(payload)


def test_maximum_credential_lengths():
    request = TokenRequest(
        username="a" * 64,
        password="b" * 128,
    )

    assert len(request.username) == 64
    assert len(request.password) == 128


def test_valid_token_response():
    response = TokenResponse(
        access_token="test-token",
        token_type="bearer",
    )

    assert response.model_dump() == {
        "access_token": "test-token",
        "token_type": "bearer",
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"access_token": "test-token"},
        {
            "access_token": "test-token",
            "token_type": "basic",
        },
        {"token_type": "bearer"},
    ],
)
def test_invalid_token_response(payload):
    with pytest.raises(ValidationError):
        TokenResponse.model_validate(payload)


def test_auth_schemas_match_contract():
    request_schema = TokenRequest.model_json_schema()
    response_schema = TokenResponse.model_json_schema()

    assert set(request_schema["required"]) == {
        "username",
        "password",
    }

    assert set(response_schema["required"]) == {
        "access_token",
        "token_type",
    }

    username = request_schema["properties"]["username"]
    password = request_schema["properties"]["password"]

    assert username["minLength"] == 1
    assert username["maxLength"] == 64
    assert password["minLength"] == 1
    assert password["maxLength"] == 128

    assert response_schema["properties"]["token_type"]["const"] == "bearer"
