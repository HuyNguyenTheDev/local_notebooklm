import json
from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from backend.core.db import SessionDep
from backend.infra.checkpoints import forget_chats
from backend.modules.auth.dependencies import CurrentUser
from backend.modules.chat.models import ChatSession
from backend.modules.chat.repository import ChatRepository
from backend.modules.chat.schemas import (
    ChatMessageRecord,
    ChatRequest,
    ChatSessionPreview,
    ChatSessionUpdate,
)
from backend.modules.chat.service import ChatService, ChatSessionNotFound, stream_answer
from backend.modules.usage.dependencies import check_budget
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


@router.post("", response_class=StreamingResponse, dependencies=[Depends(check_budget)])
async def ask_question(
    user: CurrentUser,
    workspace: CurrentWorkspace,
    body: ChatRequest,
    chat: Annotated[ChatService, Depends()],
) -> StreamingResponse:
    """Answer a question as a stream of server-sent events.

    Without a session ID, this starts a new chat session. Each event is a JSON object whose
    `type` is session, steps, token, sources, done or error.
    """
    try:
        session_id, history = await chat.save_question(workspace.id, body.session_id, body.question)
    except ChatSessionNotFound as exc:
        raise HTTPException(status_code=404, detail="Chat session not found") from exc

    events = stream_answer(
        user.id,
        workspace.id,
        session_id,
        body.question,
        history,
        body.search_mode,
        body.document_ids,
    )
    return StreamingResponse(
        (f"data: {json.dumps(event, ensure_ascii=False)}\n\n" async for event in events),
        media_type="text/event-stream",
        # Tell browsers and proxies such as nginx to pass events on immediately.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/sessions", response_model=list[ChatSessionPreview])
async def list_chat_sessions(
    workspace: CurrentWorkspace, chats: ChatRepositoryDep
) -> Sequence[ChatSession]:
    return await chats.list_sessions(workspace.id)


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageRecord])
async def list_chat_messages(
    chat_session: ChatSessionDep, chat: Annotated[ChatService, Depends()]
) -> list[ChatMessageRecord]:
    return await chat.list_messages(chat_session)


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
    await forget_chats([chat_session.id])
    await chats.delete_session(chat_session)
    await session.commit()
