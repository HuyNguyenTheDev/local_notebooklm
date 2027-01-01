"""Save what an AI run used, and what a user may still spend."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra.usage import ModelCall
from backend.modules.chat.models import ChatSession
from backend.modules.documents.models import Document
from backend.modules.study.models import Artifact
from backend.modules.usage.models import UsageEvent
from backend.modules.usage.repository import UsageRepository
from backend.modules.usage.schemas import Budget
from backend.modules.workspaces.models import Workspace

logger = logging.getLogger(__name__)


async def load_budget(usage: UsageRepository, user_id: UUID) -> Budget | None:
    """Return what the user may spend and has spent, or None if there is no limit."""
    limit = get_settings().daily_budget_usd
    if not limit:
        return None
    spent = await usage.cost_since(user_id, datetime.now(UTC) - timedelta(days=1))
    return Budget(limit_usd=limit, spent_usd=spent)


async def save_chat_usage(
    workspace_id: UUID, session_id: UUID, calls: list[ModelCall], latency_ms: int, status: str
) -> None:
    settings = get_settings()
    source = {"chat_session_id": select(ChatSession.id).where(ChatSession.id == session_id)}
    answers = [call for call in calls if call.kind == "chat"]
    searches = [call for call in calls if call.kind == "embedding"]
    events = [_event("chat", settings.chat_model, answers, latency_ms, status)]
    if searches:
        events.append(_event("search", settings.embed_model, searches, latency_ms, status))
    await _save(workspace_id, events, source)


async def save_ingest_usage(
    workspace_id: UUID, document_id: UUID, calls: list[ModelCall], latency_ms: int, status: str
) -> None:
    source = {"document_id": select(Document.id).where(Document.id == document_id)}
    event = _event("ingest", get_settings().embed_model, calls, latency_ms, status)
    await _save(workspace_id, [event], source)


async def save_study_usage(
    workspace_id: UUID, artifact_id: UUID, calls: list[ModelCall], latency_ms: int, status: str
) -> None:
    source = {"artifact_id": select(Artifact.id).where(Artifact.id == artifact_id)}
    event = _event("study", get_settings().chat_model, calls, latency_ms, status)
    await _save(workspace_id, [event], source)


def _event(
    feature: str, model: str, calls: list[ModelCall], latency_ms: int, status: str
) -> UsageEvent:
    return UsageEvent(
        feature=feature,
        model=model,
        status=status,
        input_tokens=sum(call.input_tokens for call in calls),
        output_tokens=sum(call.output_tokens for call in calls),
        cost_usd=sum(call.cost_usd for call in calls),
        latency_ms=latency_ms,
    )


async def _save(workspace_id: UUID, events: list[UsageEvent], source: dict) -> None:
    """Never raises: a problem with the statistics must not break the answer or the document."""
    try:
        async with open_session() as session, session.begin():
            owner_id = await session.scalar(
                select(Workspace.owner_id).where(Workspace.id == workspace_id)
            )
            if owner_id is None:
                return  # The workspace was deleted in the meantime
            for event in events:
                event.user_id = owner_id
                event.workspace_id = workspace_id
                for column, query in source.items():
                    # Empty if the user deleted it in the meantime
                    setattr(event, column, await session.scalar(query))
            session.add_all(events)
    except Exception:
        logger.exception("Could not save the usage of workspace %s", workspace_id)
