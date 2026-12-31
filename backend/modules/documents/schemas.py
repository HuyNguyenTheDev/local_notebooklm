from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    filename: str
    file_type: str
    parse_status: str
    created_at: datetime


class ChunkRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    file_id: UUID = Field(validation_alias="document_id")
    workspace_id: UUID
    chunk_index: int
    content: str
    token_count: int | None = None
    embed_model: str | None = None
