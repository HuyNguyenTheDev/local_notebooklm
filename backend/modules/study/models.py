from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.db import Base


class Artifact(Base):
    """Something to study with that a skill makes from the documents, such as a mind map."""

    __tablename__ = "artifacts"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'processing', 'done', 'failed')", name="status"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(Text)  # A key of SKILLS in skills.py
    title: Mapped[str] = mapped_column(Text)
    input: Mapped[dict] = mapped_column(JSONB)
    # Has only the IDs of its sources. So their text is gone when the user deletes the document.
    output: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), deferred=True)
    # repository.py explains how these work together.
    status: Mapped[str] = mapped_column(Text, default="pending")
    progress: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    error_code: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(default=0)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class QuizAttempt(Base):
    """One time that the user takes a quiz. The score is not stored, because it can be counted."""

    __tablename__ = "quiz_attempts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    artifact_id: Mapped[UUID] = mapped_column(
        ForeignKey("artifacts.id", ondelete="CASCADE"), index=True
    )
    questions: Mapped[list[int]] = mapped_column(JSONB)  # Their places in the quiz
    answers: Mapped[dict[str, int]] = mapped_column(JSONB)  # Question to choice
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
