from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.ai.workflows.skill import Progress


class ArtifactCreate(BaseModel):
    kind: str
    input: dict = {}  # Each kind has its own fields


class ArtifactPreview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    title: str
    input: dict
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
    content: dict | None  # Empty until it is done
    sources: dict[UUID, SourcePassage]  # Passages of deleted documents are missing


# Quizzes. A question is its place in the quiz, and a choice is its place in the options.


class AttemptCreate(BaseModel):
    # None means all of them. To repeat some, such as those that were wrong, list them.
    questions: list[int] | None = Field(default=None, min_length=1)


class AnswerCreate(BaseModel):
    question: int
    choice: int = Field(ge=0, le=3)


class AnswerRecord(BaseModel):
    choice: int
    correct: int
    explanation: str
    sources: list[SourcePassage]  # Passages of deleted documents are missing


class AttemptRecord(BaseModel):
    id: UUID
    questions: list[int]
    answers: dict[int, AnswerRecord]  # Only of questions that the user has answered
