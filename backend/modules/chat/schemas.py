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


class ChatMessageRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    role: str
    content: str
    source_chunks: list[UUID] = []
    created_at: datetime
