from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select

from backend.core.db import SessionDep
from backend.modules.chat.models import ChatSession, Message


class ChatRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add_session(self, workspace_id: UUID, title: str) -> ChatSession:
        chat_session = ChatSession(workspace_id=workspace_id, title=title)
        self.session.add(chat_session)
        await self.session.flush()
        return chat_session

    async def get_session(
        self, session_id: UUID, workspace_id: UUID | None = None
    ) -> ChatSession | None:
        statement = select(ChatSession).where(ChatSession.id == session_id)
        if workspace_id is not None:
            statement = statement.where(ChatSession.workspace_id == workspace_id)
        return await self.session.scalar(statement)

    async def list_sessions(self, workspace_id: UUID) -> Sequence[ChatSession]:
        statement = (
            select(ChatSession)
            .where(ChatSession.workspace_id == workspace_id)
            .order_by(ChatSession.created_at.desc())
        )
        return (await self.session.scalars(statement)).all()

    async def delete_session(self, session_id: UUID, workspace_id: UUID) -> bool:
        result = await self.session.execute(
            delete(ChatSession).where(
                ChatSession.id == session_id, ChatSession.workspace_id == workspace_id
            )
        )
        return result.rowcount > 0

    async def add_message(
        self,
        session_id: UUID,
        role: str,
        content: str,
        source_chunks: list[UUID] | None = None,
    ) -> None:
        self.session.add(
            Message(
                session_id=session_id,
                role=role,
                content=content,
                source_chunks=source_chunks or [],
            )
        )
        await self.session.flush()

    async def list_messages(self, session_id: UUID) -> Sequence[Message]:
        statement = (
            select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
        )
        return (await self.session.scalars(statement)).all()
