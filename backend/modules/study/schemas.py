from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.ai.workflows.skill import Progress


class ArtifactCreate(BaseModel):
    kind: str
    input: dict = {}  # Each kind has its own fields


class ArtifactPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    title: str
    status: str
    progress: Progress | None  # Only while it is processing
    error_code: str | None
    created_at: datetime


class SourcePassage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    filename: str
    chunk_index: int
    page_start: int | None  # Only PDF files have pages
    page_end: int | None
    content: str


class ArtifactRecord(ArtifactPreview):
    input: dict
    content: dict | None  # Empty until it is done
    sources: dict[UUID, SourcePassage]  # Passages of deleted documents are missing
