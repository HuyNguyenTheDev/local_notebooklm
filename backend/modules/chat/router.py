from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from backend.ai.rag.retrieval import EmbeddingUnavailable
from backend.core.db import SessionDep
from backend.infra.llm import LLMUnavailable
from backend.modules.chat.models import ChatSession, Message
from backend.modules.chat.repository import ChatRepository
from backend.modules.chat.schemas import (
    ChatMessageRecord,
    ChatRequest,
    ChatResponse,
    ChatSessionPreview,
    ChatSessionUpdate,
)
from backend.modules.chat.service import ChatService, ChatSessionNotFound
from backend.modules.workspaces.dependencies import CurrentWorkspace

router = APIRouter(prefix="/workspaces/{workspace_id}/chat", tags=["chat"])

ChatRepositoryDep = Annotated[ChatRepository, Depends()]


async def get_chat_session(
    session_id: UUID, workspace: CurrentWorkspace, chats: ChatRepositoryDep
) -> ChatSession:
    chat_session = await chats.get_session(session_id, workspace.id)
    if chat_session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return chat_session


ChatSessionDep = Annotated[ChatSession, Depends(get_chat_session)]


@router.post("", response_model=ChatResponse)
async def ask_question(
    workspace: CurrentWorkspace, body: ChatRequest, chat: Annotated[ChatService, Depends()]
) -> ChatResponse:
    """Answer a question. Without a session ID, this starts a new chat session."""
    try:
        return await chat.ask(workspace.id, body.question, body.session_id, body.search_mode)
    except ChatSessionNotFound as exc:
        raise HTTPException(status_code=404, detail="Chat session not found") from exc
    except EmbeddingUnavailable as exc:
        raise HTTPException(status_code=503, detail="Embedding service unavailable") from exc
    except LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail="Chat model unavailable") from exc


@router.get("/sessions", response_model=list[ChatSessionPreview])
async def list_chat_sessions(
    workspace: CurrentWorkspace, chats: ChatRepositoryDep
) -> Sequence[ChatSession]:
    return await chats.list_sessions(workspace.id)


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageRecord])
async def list_chat_messages(
    chat_session: ChatSessionDep, chats: ChatRepositoryDep
) -> Sequence[Message]:
    return await chats.list_messages(chat_session.id)


@router.patch("/sessions/{session_id}", response_model=ChatSessionPreview)
async def rename_chat_session(
    chat_session: ChatSessionDep, body: ChatSessionUpdate, session: SessionDep
) -> ChatSession:
    chat_session.title = body.title
    await session.commit()
    return chat_session


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_chat_session(
    chat_session: ChatSessionDep, chats: ChatRepositoryDep, session: SessionDep
) -> None:
    await chats.delete_session(chat_session)
    await session.commit()
