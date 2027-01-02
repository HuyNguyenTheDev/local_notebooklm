from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from backend.ai.rag.retrieval import SearchMode

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatRequest(BaseModel):
    # The frontend has the same limit in ChatBox.tsx.
    question: Annotated[NonBlank, StringConstraints(max_length=20_000)]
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


class Step(BaseModel):
    """One thing that the AI did before it answered."""

    kind: Literal[
        "recalling", "thinking", "searching", "listing", "reading", "creating", "checking"
    ]
    text: str = ""  # The thought, the search query or the file names
    # The result. Missing while the step is running, and for thoughts.
    count: int | None = None  # Passages, or documents, or mind maps and quizzes, in a list
    filenames: list[str] = []  # Of these passages, if they come from a search or the memory
    start: int | None = None  # The first passage of a reading
    total: int | None = None  # All passages of the document
    artifact_id: str | None = None  # What was asked for. Missing if it was refused.
    is_new: bool = True  # False if that already existed


class ChatMessageRecord(BaseModel):
    id: UUID
    session_id: UUID
    role: str
    content: str
    sources: list[Source]
    steps: list[Step]
    suggestions: list[str]  # Questions to ask next
    created_at: datetime
