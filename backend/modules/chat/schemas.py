from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.ai.rag.retrieval import SearchMode


class ChatRequest(BaseModel):
    question: str
    workspace_id: str
    session_id: UUID | None = None
    search_mode: SearchMode = "vector"


class ChatResponse(BaseModel):
    answer: str
    session_id: UUID
    sources: list[str] = []
    search_mode: SearchMode = "vector"


class ChatSessionCreate(BaseModel):
    workspace_id: str
    title: str | None = None


class ChatSessionUpdate(BaseModel):
    workspace_id: str
    title: str


class ChatSessionPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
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
