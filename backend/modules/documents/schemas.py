from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, PositiveInt, StringConstraints

Filename = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class UploadRequest(BaseModel):
    filename: Filename
    size_bytes: PositiveInt


class DocumentPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    file_type: str
    size_bytes: int | None
    parse_status: str
    error_code: str | None
    created_at: datetime


class UploadTicket(BaseModel):
    """Where the browser sends the file, and the Content-Type header it must use."""

    document: DocumentPreview
    upload_url: str
    content_type: str


class DocumentContent(DocumentPreview):
    raw_text: str | None


class DocumentRename(BaseModel):
    filename: Filename


class ChunkRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chunk_index: int
    content: str
    heading: str | None
    page_start: int | None
    page_end: int | None
    token_count: int | None
    embed_model: str
