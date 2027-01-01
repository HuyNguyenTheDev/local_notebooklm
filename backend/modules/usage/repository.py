from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Date, Row, cast, func, select

from backend.core.db import SessionDep
from backend.modules.chat.models import ChatSession
from backend.modules.documents.models import Document
from backend.modules.study.models import Artifact
from backend.modules.usage.models import UsageEvent

_IS_RUN = UsageEvent.feature != "search"  # A search is part of the run that answers the question
_TOKENS = UsageEvent.input_tokens + UsageEvent.output_tokens


class UsageRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def totals(self, user_id: UUID, start: datetime, end: datetime) -> Row:
        statement = select(
            func.coalesce(func.sum(UsageEvent.input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(UsageEvent.output_tokens), 0).label("output_tokens"),
            func.coalesce(func.sum(UsageEvent.cost_usd), 0).label("cost_usd"),
            func.count().filter(_IS_RUN).label("runs"),
            func.count().filter(_IS_RUN, UsageEvent.status == "failed").label("failed_runs"),
            func.count(UsageEvent.workspace_id.distinct()).label("workspaces"),
            func.avg(UsageEvent.latency_ms)
            .filter(UsageEvent.feature == "chat", UsageEvent.status == "completed")
            .label("chat_latency_ms"),
        ).where(*_in_period(user_id, start, end))
        return (await self.session.execute(statement)).one()

    async def cost_since(self, user_id: UUID, start: datetime) -> Decimal:
        statement = select(func.coalesce(func.sum(UsageEvent.cost_usd), 0)).where(
            UsageEvent.user_id == user_id, UsageEvent.created_at >= start
        )
        return await self.session.scalar(statement)

    async def daily(
        self, user_id: UUID, start: datetime, end: datetime, utc_offset: timedelta
    ) -> dict[date, Row]:
        day = cast(func.timezone("UTC", UsageEvent.created_at) + utc_offset, Date).label("day")
        rows = await self.session.execute(
            select(
                day,
                func.sum(UsageEvent.input_tokens).label("input_tokens"),
                func.sum(UsageEvent.output_tokens).label("output_tokens"),
            )
            .where(*_in_period(user_id, start, end))
            .group_by(day)
        )
        return {row.day: row for row in rows}

    async def by_model(self, user_id: UUID, start: datetime, end: datetime) -> Sequence[Row]:
        tokens = func.sum(_TOKENS).label("tokens")
        rows = await self.session.execute(
            select(
                UsageEvent.feature,
                UsageEvent.model,
                tokens,
                func.sum(UsageEvent.cost_usd).label("cost_usd"),
            )
            .where(*_in_period(user_id, start, end))
            .group_by(UsageEvent.feature, UsageEvent.model)
            .having(func.sum(_TOKENS) > 0)
            .order_by(tokens.desc())
        )
        return rows.all()

    async def list_runs(
        self, user_id: UUID, start: datetime, end: datetime, limit: int
    ) -> Sequence[Row]:
        rows = await self.session.execute(
            select(
                *(column for column in UsageEvent.__table__.columns),
                func.coalesce(Document.filename, ChatSession.title, Artifact.title).label("title"),
            )
            .outerjoin(Document, Document.id == UsageEvent.document_id)
            .outerjoin(ChatSession, ChatSession.id == UsageEvent.chat_session_id)
            .outerjoin(Artifact, Artifact.id == UsageEvent.artifact_id)
            .where(*_in_period(user_id, start, end), _IS_RUN)
            .order_by(UsageEvent.created_at.desc())
            .limit(limit)
        )
        return rows.all()


def _in_period(user_id: UUID, start: datetime, end: datetime) -> tuple:
    return (
        UsageEvent.user_id == user_id,
        UsageEvent.created_at >= start,
        UsageEvent.created_at < end,
    )
