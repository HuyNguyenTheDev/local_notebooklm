from datetime import datetime
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.db import Base

EMBEDDING_DIMENSIONS = 1024  # Output size of BAAI/bge-m3. Changing it needs a migration.


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "parse_status IN ('uploading', 'pending', 'processing', 'done', 'failed')",
            name="parse_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(Text)
    file_type: Mapped[str] = mapped_column(Text)
    # Empty for documents uploaded before files were kept in storage
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    # repository.py explains how these four work together.
    parse_status: Mapped[str] = mapped_column(Text, default="uploading")
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    error_code: Mapped[str | None] = mapped_column(Text)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    # Large columns are deferred: they load only when a query asks for them.
    raw_text: Mapped[str | None] = mapped_column(Text, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("document_id", "chunk_index"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    # Only for PDF files. The first page is 1.
    page_start: Mapped[int | None]
    page_end: Mapped[int | None]
    token_count: Mapped[int | None]
    embed_model: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS), deferred=True)
    # Postgres keeps this in sync with `content`, so there is nothing to refresh by hand.
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', content)", persisted=True), deferred=True
    )


class FileDeletion(Base):
    """Stored files that must still be deleted. Each prefix is a folder in the storage bucket."""

    __tablename__ = "file_deletions"

    prefix: Mapped[str] = mapped_column(Text, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
