from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from backend.ai.rag.retrieval import SearchMode

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatRequest(BaseModel):
    question: NonBlank
    session_id: UUID | None = None
    search_mode: SearchMode = "hybrid"
    # Search only these documents. None means all of them. An empty list means no search at all: the
    # model then answers from general knowledge.
    document_ids: list[UUID] | None = None


class ChatSessionUpdate(BaseModel):
    title: Annotated[NonBlank, StringConstraints(max_length=80)]


class ChatSessionPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime


class Source(BaseModel):
    """A chunk that the model was given for an answer."""

    number: int  # Starts at 1. Numbers of deleted chunks are left out, the others do not change.
    filename: str
    chunk_index: int
    page_start: int | None  # Only PDF files have pages
    page_end: int | None
    content: str


class ChatMessageRecord(BaseModel):
    id: UUID
    session_id: UUID
    role: str
    content: str
    sources: list[Source]
    created_at: datetime
