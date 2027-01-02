"""What the chat agent knows about studies: the mind maps and quizzes made from the documents."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from backend.ai.rag.context import quote

_MAX_NAMES = 3
_STATUS = {"pending": "waiting", "processing": "being created", "done": "done", "failed": "failed"}


@dataclass(frozen=True)
class Study:
    id: UUID
    kind: str
    title: str
    status: str  # A key of _STATUS
    filenames: list[str]
    created_on: date
    details: str = ""  # Such as the number of questions


class StudyRefused(Exception):
    """The text tells the model why."""


class Studies(Protocol):
    async def create(
        self, kind: str, document_ids: list[UUID], options: dict, make_another: bool
    ) -> tuple[Study, bool]:
        """Return the study, and whether it is started now. If not, the same one already exists."""
        ...

    async def list_recent(self) -> tuple[list[Study], int]:
        """Return the newest ones, and how many there are."""
        ...


def list_some(filenames: list[str]) -> str:
    rest = len(filenames) - _MAX_NAMES
    return ", ".join([*filenames[:_MAX_NAMES], *([f"+{rest}"] if rest > 0 else [])])


def describe_study(study: Study) -> str:
    files = list_some([quote(name, 200) for name in study.filenames]) or "deleted documents"
    title = quote(study.title, 200)
    about = ", ".join(
        filter(None, [f"{study.kind} of {files}", study.details, str(study.created_on)])
    )
    return f'"{title}" ({about}): {_STATUS[study.status]}'


def describe_studies(studies: list[Study], total: int) -> str:
    if not studies:
        return "Nothing was created yet."
    lines = [f"{number}. {describe_study(study)}" for number, study in enumerate(studies, 1)]
    if total > len(studies):
        lines.append(f"{total - len(studies)} older ones are not listed.")
    return "\n".join(lines)


def describe_earlier_study(study: Study | None, files: str, is_new: bool) -> str:
    """For the history: what became of a study of these files that the model gave to the user."""
    origin = "You created this for" if is_new else "This already existed at the time of"
    # A deleted one is no longer in the database, so only the chat still knows its files.
    now = describe_study(study) if study else f"of {quote(files, 200)}: deleted by the user"
    return f"{origin} the question above. Its status now: {now}"
