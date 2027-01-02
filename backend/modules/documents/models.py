from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.db import Base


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
    """A passage of a document. Its vectors are in Qdrant, under the same ID."""

    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("document_id", "chunk_index"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    # The headings above it, such as "Chapter 2 > Article 5". Empty if none were found.
    heading: Mapped[str | None] = mapped_column(Text)
    # Only for PDF files. The first page is 1.
    page_start: Mapped[int | None]
    page_end: Mapped[int | None]
    token_count: Mapped[int | None]
    embed_model: Mapped[str] = mapped_column(Text)


class Deletion(Base):
    """A deleted document or workspace whose files and vectors must still be deleted."""

    __tablename__ = "deletions"

    id: Mapped[UUID] = mapped_column(primary_key=True)  # Of the document or the workspace
    workspace_id: Mapped[UUID]
    document_id: Mapped[UUID | None]  # Empty if the whole workspace was deleted
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
