from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from backend.core import security
from backend.core.config import Settings, get_settings

USER_ID = uuid4()


def make_token(secret=None, algorithm="HS256", **changes):
    claims = {
        "sub": str(USER_ID),
        "aud": "notebook-api",
        "exp": datetime.now(UTC) + timedelta(minutes=1),
        **changes,
    }
    claims = {key: value for key, value in claims.items() if value is not None}
    key = get_settings().jwt_secret.get_secret_value() if secret is None else secret
    return jwt.encode(claims, key, algorithm=algorithm)


def test_access_token_round_trip():
    assert security.read_access_token(security.create_access_token(USER_ID)) == USER_ID
    assert security.read_access_token(make_token()) == USER_ID


@pytest.mark.parametrize(
    "token",
    [
        "garbage",
        make_token(secret="another-secret-that-is-long-enough"),
        make_token(secret="", algorithm="none"),
        make_token(exp=datetime.now(UTC) - timedelta(seconds=1)),
        make_token(exp=None),
        make_token(aud="another-app"),
        make_token(sub="not-a-uuid"),
    ],
    ids=["garbage", "wrong key", "unsigned", "expired", "no expiry", "wrong app", "bad user"],
)
def test_invalid_access_tokens_are_rejected(token):
    assert security.read_access_token(token) is None


async def test_password_is_stored_as_a_salted_hash():
    first = await security.hash_password("correct horse battery")
    second = await security.hash_password("correct horse battery")

    assert first.startswith("$argon2id$")
    assert first != second
    assert await security.verify_password("correct horse battery", first)
    assert not await security.verify_password("wrong", first)
    assert not await security.verify_password("correct horse battery", None)


def test_public_development_secret_is_refused_in_production():
    secret = "local_dev_only_not_a_real_secret_000"

    assert Settings(jwt_secret=secret, cookie_secure=False)
    with pytest.raises(ValidationError, match="public development value"):
        Settings(jwt_secret=secret, cookie_secure=True)
