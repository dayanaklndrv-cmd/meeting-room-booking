from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from starlette.concurrency import run_in_threadpool

from src.core.config import get_settings

password_hasher = PasswordHash.recommended()


async def hash_password(password: str) -> str:
    """Create a secure hash of a password."""
    return await run_in_threadpool(
        password_hasher.hash,
        password,
    )


async def verify_password(
    password: str,
    password_hash: str,
) -> bool:
    """Verify a password against its stored hash."""
    return await run_in_threadpool(
        password_hasher.verify,
        password,
        password_hash,
    )


def create_access_token(user_id: int) -> str:
    """Create a signed JWT access token."""
    if not 1 <= user_id <= 2**63 - 1:
        raise ValueError("User ID must be positive")

    settings = get_settings()

    now = datetime.now(UTC)

    expires_at = now + timedelta(
        minutes=settings.jwt_access_token_expire_minutes,
    )

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> int:
    """Validate an access token and return its user ID."""
    settings = get_settings()

    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={
            "require": [
                "sub",
                "iat",
                "exp",
                "type",
            ],
        },
    )

    if payload["type"] != "access":
        raise jwt.InvalidTokenError("Invalid token type")

    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError) as error:
        raise jwt.InvalidTokenError("Invalid token subject") from error

    if not 1 <= user_id <= 2**63 - 1:
        raise jwt.InvalidTokenError("Invalid user ID")

    return user_id
