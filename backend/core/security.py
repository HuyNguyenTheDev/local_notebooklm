"""Password hashing and login tokens. Nothing here knows about HTTP or the database."""

import asyncio
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from backend.core.config import get_settings

ACCESS_TOKEN_LIFETIME = timedelta(minutes=15)
REFRESH_TOKEN_LIFETIME = timedelta(days=30)

_AUDIENCE = "notebook-api"
_password_hash = PasswordHash.recommended()  # Argon2id


async def hash_password(password: str) -> str:
    # Argon2 is slow on purpose, so run it in a thread to keep serving other requests.
    return await asyncio.to_thread(_password_hash.hash, password)


async def verify_password(password: str, hashed: str | None) -> bool:
    """Check a password. Pass None when the user does not exist.

    An unknown email takes as long as a wrong password, so response time does not reveal
    which emails are registered.
    """
    is_correct = await asyncio.to_thread(
        _password_hash.verify, password, hashed or await asyncio.to_thread(_dummy_hash)
    )
    return is_correct and hashed is not None


@lru_cache
def _dummy_hash() -> str:
    return _password_hash.hash(secrets.token_urlsafe())


def create_access_token(user_id: UUID) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "aud": _AUDIENCE,
        "iat": now,
        "exp": now + ACCESS_TOKEN_LIFETIME,
    }
    return jwt.encode(claims, get_settings().jwt_secret.get_secret_value(), algorithm="HS256")


def read_access_token(token: str) -> UUID | None:
    """Return the user ID, or None if the token is forged, expired or malformed."""
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            audience=_AUDIENCE,
            options={"require": ["exp", "sub"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    # A fast hash is enough: unlike a password, the token is too random to guess.
    return hashlib.sha256(token.encode()).hexdigest()
