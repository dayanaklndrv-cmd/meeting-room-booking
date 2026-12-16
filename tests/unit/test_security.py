from datetime import UTC, datetime, timedelta

import jwt
import pytest

from src.core.config import get_settings
from src.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


@pytest.mark.asyncio
async def test_password_is_hashed():
    password = "test-password"

    password_hash = await hash_password(password)

    assert password_hash != password
    assert password_hash.startswith("$argon2id$")


@pytest.mark.asyncio
async def test_password_verification():
    password_hash = await hash_password("test-password")

    assert await verify_password(
        "test-password",
        password_hash,
    )

    assert not await verify_password(
        "wrong-password",
        password_hash,
    )


@pytest.mark.asyncio
async def test_password_hashes_use_random_salt():
    first = await hash_password("test-password")
    second = await hash_password("test-password")

    assert first != second

    assert await verify_password("test-password", first)
    assert await verify_password("test-password", second)


def test_access_token_round_trip():
    token = create_access_token(42)

    assert decode_access_token(token) == 42


@pytest.mark.parametrize("user_id", [0, -1, -100])
def test_token_rejects_invalid_user_id(user_id):
    with pytest.raises(ValueError):
        create_access_token(user_id)


def test_malformed_token_is_rejected():
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token("invalid-token")


def test_token_with_wrong_signature_is_rejected():
    settings = get_settings()
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": "42",
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "type": "access",
        },
        "x" * 64,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_expired_token_is_rejected():
    settings = get_settings()
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": "42",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
            "type": "access",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_wrong_token_type_is_rejected():
    settings = get_settings()
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": "42",
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "type": "refresh",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_unsigned_token_is_rejected():
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": "42",
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "type": "access",
        },
        key="",
        algorithm="none",
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


@pytest.mark.parametrize(
    "subject",
    ["invalid-user", "", "1.5", "0", "-1"],
)
def test_token_with_invalid_subject_is_rejected(subject):
    settings = get_settings()
    now = datetime.now(UTC)

    token = jwt.encode(
        {
            "sub": subject,
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "type": "access",
        },
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


@pytest.mark.parametrize(
    "missing_claim",
    ["sub", "iat", "exp", "type"],
)
def test_token_with_missing_claim_is_rejected(missing_claim):
    settings = get_settings()
    now = datetime.now(UTC)

    payload = {
        "sub": "42",
        "iat": now,
        "exp": now + timedelta(minutes=10),
        "type": "access",
    }

    del payload[missing_claim]

    token = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)
