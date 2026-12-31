from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from backend.ai.rag.retrieval import EmbeddingUnavailable
from backend.core.db import SessionDep
from backend.modules.chat.models import ChatSession, Message
from backend.modules.chat.repository import ChatRepository
from backend.modules.chat.schemas import (
    ChatMessageRecord,
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionPreview,
    ChatSessionUpdate,
)
from backend.modules.chat.service import ChatService, ChatSessionNotFound, clean_title
from backend.modules.workspaces.dependencies import (
    QueryWorkspace,
    WorkspaceRepositoryDep,
    require_workspace,
)

router = APIRouter(prefix="/chat", tags=["chat"])

ChatRepositoryDep = Annotated[ChatRepository, Depends()]


@router.get("/sessions", response_model=list[ChatSessionPreview])
async def list_chat_sessions(
    workspace: QueryWorkspace, chats: ChatRepositoryDep
) -> Sequence[ChatSession]:
    return await chats.list_sessions(workspace.id)


@router.post("/sessions", response_model=ChatSessionPreview, status_code=201)
async def create_chat_session(
    body: ChatSessionCreate,
    workspaces: WorkspaceRepositoryDep,
    chats: ChatRepositoryDep,
    session: SessionDep,
) -> ChatSession:
    workspace = await require_workspace(body.workspace_id, workspaces)
    chat_session = await chats.add_session(workspace.id, clean_title(body.title))
    await session.commit()
    return chat_session


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageRecord])
async def list_chat_messages(session_id: UUID, chats: ChatRepositoryDep) -> Sequence[Message]:
    if await chats.get_session(session_id) is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return await chats.list_messages(session_id)


@router.delete("/sessions/{session_id}")
async def delete_chat_session(
    session_id: UUID, workspace: QueryWorkspace, chats: ChatRepositoryDep, session: SessionDep
) -> dict:
    if not await chats.delete_session(session_id, workspace.id):
        raise HTTPException(status_code=404, detail="Chat session not found")
    await session.commit()
    return {"status": "deleted", "id": str(session_id)}


@router.patch("/sessions/{session_id}", response_model=ChatSessionPreview)
async def rename_chat_session(
    session_id: UUID,
    body: ChatSessionUpdate,
    workspaces: WorkspaceRepositoryDep,
    chats: ChatRepositoryDep,
    session: SessionDep,
) -> ChatSession:
    workspace = await require_workspace(body.workspace_id, workspaces)
    chat_session = await chats.get_session(session_id, workspace.id)
    if chat_session is None:
        raise HTTPException(status_code=404, detail="Chat session not found")
    chat_session.title = clean_title(body.title)
    await session.commit()
    return chat_session


@router.post("", response_model=ChatResponse)
async def ask_question(
    body: ChatRequest,
    workspaces: WorkspaceRepositoryDep,
    chat: Annotated[ChatService, Depends()],
) -> ChatResponse:
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    workspace = await require_workspace(body.workspace_id, workspaces)
    try:
        return await chat.ask(workspace.id, question, body.session_id, body.search_mode)
    except ChatSessionNotFound as exc:
        raise HTTPException(status_code=404, detail="Chat session not found") from exc
    except EmbeddingUnavailable as exc:
        raise HTTPException(status_code=503, detail="Embedding service unavailable") from exc
