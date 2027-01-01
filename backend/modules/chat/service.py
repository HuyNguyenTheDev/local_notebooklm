"""Answer a question from the documents in a workspace."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Coroutine
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import Depends

from backend.ai.agents.chat import (
    Answer,
    CreateStudy,
    Creating,
    Listing,
    Reading,
    Recalling,
    Searching,
    StepResult,
    StudyRefused,
    Thinking,
    Token,
    run_chat_agent,
)
from backend.ai.rag.citations import cited_numbers
from backend.ai.rag.library import Library
from backend.ai.rag.retrieval import (
    RetrievedChunk,
    SearchMode,
    SearchUnavailable,
    load_chunks,
)
from backend.core.db import SessionDep, open_session
from backend.infra.checkpoints import get_checkpointer
from backend.infra.llm import LLMUnavailable
from backend.infra.tracing import start_trace
from backend.infra.usage import look_up_unfinished, start_recording
from backend.modules.chat.models import ChatSession
from backend.modules.chat.repository import ChatRepository
from backend.modules.chat.schemas import ChatMessageRecord, Source, Step
from backend.modules.study.service import NoDocuments, create_artifact
from backend.modules.usage.repository import UsageRepository
from backend.modules.usage.service import load_budget, save_chat_usage
from backend.modules.workspaces.models import Workspace

logger = logging.getLogger(__name__)

_MAX_TITLE_CHARS = 80

# asyncio itself does not keep background tasks alive.
_background: set[asyncio.Task] = set()


class ChatSessionNotFound(Exception):
    pass


class ChatService:
    def __init__(self, session: SessionDep, chats: Annotated[ChatRepository, Depends()]) -> None:
        self.session = session
        self.chats = chats

    async def save_question(
        self, workspace_id: UUID, session_id: UUID | None, question: str
    ) -> tuple[UUID, list[dict]]:
        """Save the question, in a new session if needed. Return the session ID and history."""
        history: list[dict] = []
        if session_id is None:
            chat_session = await self.chats.add_session(workspace_id, question[:_MAX_TITLE_CHARS])
        else:
            chat_session = await self.chats.get_session(session_id, workspace_id)
            if chat_session is None:
                raise ChatSessionNotFound
            messages = await self.chats.list_messages(session_id)
            history = [{"role": m.role, "content": m.content} for m in messages]
        await self.chats.add_message(chat_session.id, "user", question)
        await self.session.commit()
        return chat_session.id, history

    async def list_messages(self, chat_session: ChatSession) -> list[ChatMessageRecord]:
        """Return the messages together with the sources of each answer."""
        messages = await self.chats.list_messages(chat_session.id)
        shown = {
            message.id: [
                (number, message.source_chunks[number - 1])
                for number in _numbers_to_show(message.content, len(message.source_chunks))
            ]
            for message in messages
        }
        chunk_ids = {chunk_id for sources in shown.values() for _, chunk_id in sources}
        chunks = await load_chunks(self.session, chat_session.workspace_id, chunk_ids)
        return [
            ChatMessageRecord(
                id=message.id,
                session_id=message.session_id,
                role=message.role,
                content=message.content,
                sources=[
                    _to_source(number, chunks[chunk_id])
                    for number, chunk_id in shown[message.id]
                    if chunk_id in chunks
                ],
                steps=message.steps,
                suggestions=message.suggestions,
                created_at=message.created_at,
            )
            for message in messages
        ]


def _numbers_to_show(answer: str, source_count: int) -> list[int]:
    """The sources that the answer cites. An answer without citations shows all of them.

    Reading a document finds all of its passages, and a list of those says nothing.
    """
    cited = sorted(number for number in cited_numbers(answer) if 1 <= number <= source_count)
    return cited or list(range(1, source_count + 1))


def _to_source(number: int, chunk: RetrievedChunk) -> Source:
    return Source(
        number=number,
        filename=chunk.filename,
        chunk_index=chunk.chunk_index,
        page_start=chunk.page_start,
        page_end=chunk.page_end,
        content=chunk.content,
    )


def _study_creator(user_id: UUID, workspace_id: UUID) -> CreateStudy:
    """The only thing that the agent can change, and only in this workspace."""

    async def create(kind: str, document_ids: list[UUID], language: str) -> UUID:
        async with open_session() as session:
            # The question was within the limit, but other runs may have used up the rest since.
            budget = await load_budget(UsageRepository(session), user_id)
            if budget and budget.is_used_up:
                raise StudyRefused("the user's AI budget for 24 hours is used up.")
            workspace = await session.get(Workspace, workspace_id)
            input = {"language": language, "document_ids": [str(id) for id in document_ids]}
            try:
                if workspace is None:
                    raise NoDocuments
                artifact = await create_artifact(session, workspace, kind, input)
            except NoDocuments as exc:
                raise StudyRefused("these documents were just deleted.") from exc
            return artifact.id

    return create


async def stream_answer(
    user_id: UUID,
    workspace_id: UUID,
    session_id: UUID,
    question: str,
    history: list[dict],
    search_mode: SearchMode,
    document_ids: list[UUID] | None,
) -> AsyncIterator[dict]:
    """Yield the events the browser receives. The answer is saved only when it is complete.

    This runs after the request's database session has closed, so it opens its own.
    """
    library = None if document_ids == [] else Library(workspace_id, search_mode, document_ids)
    calls = start_recording()
    trace = start_trace(
        "chat",
        user_id=user_id,
        session_id=session_id,
        input=question,
        metadata={"workspace_id": str(workspace_id), "search_mode": search_mode},
    )
    started = time.monotonic()
    steps: list[dict] = []
    is_counted = False

    async def save_usage(status: str) -> None:
        nonlocal is_counted
        latency_ms = round((time.monotonic() - started) * 1000)
        if any(call.unfinished_id for call in calls):
            _run_later(save_when_known(status, latency_ms))  # Nobody should have to wait for this
        else:
            await save_chat_usage(workspace_id, session_id, calls, latency_ms, status)
        is_counted = True

    async def save_when_known(status: str, latency_ms: int) -> None:
        known = await look_up_unfinished(calls)
        await save_chat_usage(workspace_id, session_id, known, latency_ms, status)

    def add_step(kind: str, text: str = "") -> dict:
        steps.append(Step(kind=kind, text=text).model_dump())
        return show_steps()

    def show_steps() -> dict:
        """All the steps so far, so the browser does not have to put them together."""
        return {"type": "steps", "steps": [step.copy() for step in steps]}

    agent = run_chat_agent(
        question,
        history,
        library,
        checkpointer=get_checkpointer(),
        session_id=session_id,
        create_study=_study_creator(user_id, workspace_id),
    )

    async def stop_and_save() -> None:
        await agent.aclose()
        trace.end("The user left", level="WARNING")
        if calls:  # Otherwise nothing was spent
            await save_usage("failed")

    try:
        yield {"type": "session", "session_id": str(session_id)}
        async for event in agent:
            match event:
                case Recalling():
                    yield add_step("recalling")
                case Thinking(text):
                    yield add_step("thinking", text)
                case Searching(query):
                    yield add_step("searching", query)
                case Listing():
                    yield add_step("listing")
                case Reading(filename):
                    yield add_step("reading", filename)
                case Creating(filenames):
                    yield add_step("creating", filenames)
                case StepResult():
                    steps[-1] |= asdict(event)
                    yield show_steps()
                case Token(text):
                    yield {"type": "token", "text": text}
                case Answer(text, chunks, suggestions):
                    async with open_session() as session, session.begin():
                        await ChatRepository(session).add_message(
                            session_id,
                            "assistant",
                            text,
                            [chunk.id for chunk in chunks],
                            steps,
                            suggestions,
                        )
                    trace.update(output=text)
                    trace.end()
                    # Before the last events, because the browser may leave once it has them.
                    await save_usage("completed")
                    sources = [
                        _to_source(number, chunks[number - 1]).model_dump()
                        for number in _numbers_to_show(text, len(chunks))
                    ]
                    yield {"type": "sources", "sources": sources}
                    if suggestions:
                        yield {"type": "suggestions", "suggestions": suggestions}
                    yield {"type": "done"}
        return
    except (asyncio.CancelledError, GeneratorExit):
        # The user left. This code is being cancelled and can no longer wait for the database.
        if not is_counted:
            _run_later(stop_and_save())
        raise
    except SearchUnavailable:
        logger.exception("Search failed")
        error_code = "search_unavailable"
    except LLMUnavailable:
        error_code = "model_unavailable"
    except Exception:
        # The response has already started, so an HTTP error status is no longer possible.
        logger.exception("Chat failed")
        error_code = "internal"
    trace.end(error_code)
    await save_usage("failed")
    yield {"type": "error", "code": error_code}


def _run_later(work: Coroutine) -> None:
    task = asyncio.create_task(work)
    _background.add(task)
    task.add_done_callback(_background.discard)
