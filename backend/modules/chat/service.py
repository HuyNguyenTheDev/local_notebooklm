"""Answer a question from the documents in a workspace."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends

from backend.ai.rag.retrieval import SearchMode, search_chunks
from backend.core.db import SessionDep
from backend.infra.llm import ask_llm
from backend.modules.chat.models import ChatSession
from backend.modules.chat.repository import ChatRepository
from backend.modules.chat.schemas import ChatResponse

DEFAULT_TITLE = "New chat"

_TOP_K = 5
_MAX_CONTEXT_CHARS = 12000
_MAX_CHUNK_CHARS = 2500
_MAX_SOURCE_CHARS = 1200
_NO_CONTEXT = "Không tìm thấy tài liệu liên quan trong workspace này."


class ChatSessionNotFound(Exception):
    pass


class ChatService:
    def __init__(self, session: SessionDep, chats: Annotated[ChatRepository, Depends()]) -> None:
        self.session = session
        self.chats = chats

    async def ask(
        self,
        workspace_id: UUID,
        question: str,
        session_id: UUID | None,
        search_mode: SearchMode,
    ) -> ChatResponse:
        chat_session, history = await self._load(workspace_id, session_id)
        # Each commit before a slow network call returns the database connection to the pool.
        await self.session.commit()

        chunks = await search_chunks(self.session, workspace_id, question, search_mode, _TOP_K)

        if chat_session is None:
            chat_session = await self.chats.add_session(workspace_id, clean_title(question))
        elif not history and chat_session.title == DEFAULT_TITLE:
            chat_session.title = clean_title(question)
        await self.chats.add_message(chat_session.id, "user", question)
        await self.session.commit()

        context = build_context([chunk.content for chunk in chunks]) or _NO_CONTEXT
        answer = await ask_llm(question=question, context=context, history=history)

        await self.chats.add_message(
            chat_session.id, "assistant", answer, [chunk.id for chunk in chunks]
        )
        await self.session.commit()

        return ChatResponse(
            answer=answer,
            session_id=chat_session.id,
            sources=[truncate(chunk.content, _MAX_SOURCE_CHARS) for chunk in chunks],
            search_mode=search_mode,
        )

    async def _load(
        self, workspace_id: UUID, session_id: UUID | None
    ) -> tuple[ChatSession | None, list[dict]]:
        if session_id is None:
            return None, []
        chat_session = await self.chats.get_session(session_id, workspace_id)
        if chat_session is None:
            raise ChatSessionNotFound
        messages = await self.chats.list_messages(session_id)
        return chat_session, [{"role": m.role, "content": m.content} for m in messages]


def clean_title(title: str | None) -> str:
    return (title or "").strip()[:80] or DEFAULT_TITLE


def build_context(chunks: list[str]) -> str:
    """Join chunks into numbered passages without exceeding the context budget."""
    parts: list[str] = []
    remaining = _MAX_CONTEXT_CHARS
    for index, chunk in enumerate(chunks, start=1):
        label = f"[Chunk {index}]: "
        budget = min(_MAX_CHUNK_CHARS, remaining - len(label))
        if budget <= 0:
            break
        part = label + truncate(chunk, budget)
        parts.append(part)
        remaining -= len(part) + 1  # The newline that joins the parts
    return "\n".join(parts)


def truncate(text: str, max_chars: int) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    suffix = "... [truncated]"
    if max_chars <= len(suffix):
        return cleaned[:max_chars]
    return cleaned[: max_chars - len(suffix)].rstrip() + suffix
