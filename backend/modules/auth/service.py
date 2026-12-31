"""Register, log in, and keep a login alive with rotating refresh tokens."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends

from backend.core.db import SessionDep
from backend.core.security import (
    REFRESH_TOKEN_LIFETIME,
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from backend.modules.auth.models import User
from backend.modules.auth.repository import AuthRepository

logger = logging.getLogger(__name__)

# A browser may send a token twice: from two tabs, or after a reload that lost the first response.
REUSE_GRACE_PERIOD = timedelta(seconds=10)


class EmailTaken(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class InvalidRefreshToken(Exception):
    pass


@dataclass(frozen=True)
class TokenPair:
    access: str
    refresh: str


class AuthService:
    def __init__(self, session: SessionDep, auth: Annotated[AuthRepository, Depends()]) -> None:
        self.session = session
        self.auth = auth

    async def register(self, email: str, password: str) -> tuple[User, TokenPair]:
        user = await self.auth.add_user(email, await hash_password(password))
        if user is None:
            raise EmailTaken
        tokens = await self._issue_tokens(user.id, family_id=uuid4())
        await self.session.commit()
        return user, tokens

    async def login(self, email: str, password: str) -> tuple[User, TokenPair]:
        user = await self.auth.get_user_by_email(email)
        is_correct = await verify_password(password, user.password_hash if user else None)
        if user is None or not is_correct:
            raise InvalidCredentials
        await self.auth.delete_expired_tokens(user.id)
        tokens = await self._issue_tokens(user.id, family_id=uuid4())
        await self.session.commit()
        return user, tokens

    async def refresh(self, raw_token: str) -> TokenPair:
        token = await self.auth.lock_refresh_token(hash_refresh_token(raw_token))
        now = datetime.now(UTC)
        if token is None or token.revoked_at is not None or token.expires_at <= now:
            raise InvalidRefreshToken

        if token.used_at is not None and now - token.used_at > REUSE_GRACE_PERIOD:
            # The real user already exchanged this token, so someone else may hold a copy.
            # We cannot tell which one is asking: end the login for both.
            logger.warning("Refresh token reused, revoking family %s", token.family_id)
            await self.auth.revoke_family(token.family_id)
            await self.session.commit()
            raise InvalidRefreshToken

        token.used_at = token.used_at or now
        tokens = await self._issue_tokens(token.user_id, token.family_id)
        await self.session.commit()
        return tokens

    async def logout(self, raw_token: str) -> None:
        token = await self.auth.lock_refresh_token(hash_refresh_token(raw_token))
        if token is not None:
            await self.auth.revoke_family(token.family_id)
            await self.session.commit()

    async def _issue_tokens(self, user_id: UUID, family_id: UUID) -> TokenPair:
        refresh = new_refresh_token()
        await self.auth.add_refresh_token(
            user_id,
            family_id,
            hash_refresh_token(refresh),
            expires_at=datetime.now(UTC) + REFRESH_TOKEN_LIFETIME,
        )
        return TokenPair(access=create_access_token(user_id), refresh=refresh)
