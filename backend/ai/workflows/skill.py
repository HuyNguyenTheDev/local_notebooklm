"""What every skill has in common. A skill turns documents into something to study with."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

LANGUAGES = {"vi": "Vietnamese", "en": "English"}  # For the model


class StudyInput(BaseModel):
    """What the user chooses. Skills with more choices extend this."""

    language: Literal["vi", "en"] = "vi"  # Of the result
    # None means every document that is ready.
    document_ids: list[UUID] | None = Field(default=None, min_length=1)


class ModelAnswer(BaseModel):
    """What a model returns. OpenRouter needs "additionalProperties": false in the JSON schema."""

    model_config = ConfigDict(extra="forbid")


class Progress(BaseModel):
    step: Literal["reading", "arranging", "writing", "checking"]
    done: int = 0  # Finished parts of this step
    total: int = 1


class StudyFailed(Exception):
    """Trying again would not help."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class View:
    """What the browser may see of a result."""

    content: BaseModel
    passage_ids: list[UUID]


ReportProgress = Callable[[Progress], Awaitable[None]]


@dataclass(frozen=True)
class Skill:
    input_schema: type[StudyInput]
    output_schema: type[BaseModel]  # Needs a `title`
    run: Callable[[UUID, Any, ReportProgress], Awaitable[BaseModel]]
    show: Callable[[Any], View]
