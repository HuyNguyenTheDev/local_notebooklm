"""What the chat agent may do with the mind maps and quizzes of one workspace."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.agents.study import Study, StudyRefused, describe_earlier_study
from backend.core.db import open_session
from backend.modules.chat.models import Message
from backend.modules.study import tasks
from backend.modules.study.models import Artifact
from backend.modules.study.repository import ArtifactRepository
from backend.modules.study.service import NoDocuments, create_artifact
from backend.modules.usage.repository import UsageRepository
from backend.modules.usage.service import load_budget
from backend.modules.workspaces.models import Workspace

_MAX_LISTED = 10


class WorkspaceStudies:
    """Opens its own database sessions, because the agent runs after that of the request."""

    def __init__(self, user_id: UUID, workspace_id: UUID) -> None:
        self.user_id = user_id
        self.workspace_id = workspace_id

    async def create(
        self, kind: str, document_ids: list[UUID], options: dict, make_another: bool
    ) -> tuple[Study, bool]:
        """The only thing that the agent can change.

        The model may ask for something that the user already has, and each one costs money. So
        the same one is never made twice at a time, and later only if the user wants another one.
        """
        async with open_session() as session:
            artifacts = ArtifactRepository(session)
            same = await artifacts.find_same(self.workspace_id, kind, document_ids, options)
            if same and same.status in ("pending", "processing"):
                return await _to_study(session, same), False
            if same and same.status == "done" and not make_another:
                return await _to_study(session, same), False

            # The question was within the limit, but other runs may have used up the rest since.
            budget = await load_budget(UsageRepository(session), self.user_id)
            if budget and budget.is_used_up:
                raise StudyRefused("the user's AI budget for 24 hours is used up.")
            if same and same.status == "failed":
                if await artifacts.queue_again(same.id):
                    await session.commit()
                    await tasks.enqueue_run(same.id)
                return await _to_study(session, same), True
            workspace = await session.get(Workspace, self.workspace_id)
            input = options | {"document_ids": [str(id) for id in document_ids]}
            try:
                if workspace is None:
                    raise NoDocuments
                artifact = await create_artifact(session, workspace, kind, input)
            except NoDocuments as exc:
                raise StudyRefused("these documents were just deleted.") from exc
            return await _to_study(session, artifact), True

    async def list_recent(self) -> tuple[list[Study], int]:
        async with open_session() as session:
            found = await ArtifactRepository(session).list_by_workspace(self.workspace_id)
            return [await _to_study(session, item) for item in found[:_MAX_LISTED]], len(found)


async def describe_created(
    session: AsyncSession, workspace_id: UUID, messages: Sequence[Message]
) -> dict[UUID, str]:
    """Say for each answer that created something what has become of it, by the message ID."""
    steps = {
        message.id: step
        for message in messages
        for step in message.steps
        if step.get("artifact_id")
    }
    if not steps:
        return {}
    found = await ArtifactRepository(session).list_by_workspace(workspace_id)
    artifacts = {str(artifact.id): artifact for artifact in found}
    texts = {}
    for message_id, step in steps.items():
        artifact = artifacts.get(step["artifact_id"])
        study = await _to_study(session, artifact) if artifact else None
        texts[message_id] = describe_earlier_study(study, step["text"], step.get("is_new", True))
    return texts


async def _to_study(session: AsyncSession, artifact: Artifact) -> Study:
    names = await ArtifactRepository(session).list_filenames(artifact)
    created_on = artifact.created_at.date()
    details = ""
    if artifact.kind == "quiz":
        details = f"{artifact.input['question_count']} questions, {artifact.input['difficulty']}"
    return Study(
        artifact.id, artifact.kind, artifact.title, artifact.status, names, created_on, details
    )
