from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert

from backend.core.db import SessionDep
from backend.modules.auth.models import RefreshToken, User


class AuthRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add_user(self, email: str, password_hash: str) -> User | None:
        """Create a user. Return None if the email is taken."""
        return await self.session.scalar(
            insert(User)
            .values(email=email, password_hash=password_hash)
            .on_conflict_do_nothing(index_elements=["email"])
            .returning(User)
        )

    async def get_user(self, user_id: UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_user_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email))

    async def add_refresh_token(
        self, user_id: UUID, family_id: UUID, token_hash: str, expires_at: datetime
    ) -> None:
        self.session.add(
            RefreshToken(
                user_id=user_id,
                family_id=family_id,
                token_hash=token_hash,
                expires_at=expires_at,
            )
        )
        await self.session.flush()

    async def lock_refresh_token(self, token_hash: str) -> RefreshToken | None:
        """Load a token and make other requests for it wait until this transaction ends."""
        return await self.session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
        )

    async def revoke_family(self, family_id: UUID) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=func.now())
        )

    async def delete_expired_tokens(self, user_id: UUID) -> None:
        await self.session.execute(
            delete(RefreshToken).where(
                RefreshToken.user_id == user_id, RefreshToken.expires_at < func.now()
            )
        )
