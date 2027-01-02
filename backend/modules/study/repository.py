"""Queries for artifacts.

The states and `next_check_at` work like those of documents, see documents/repository.py:

    pending -> processing -> done or failed
"""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import undefer

from backend.core.db import SessionDep
from backend.modules.documents.models import Chunk, Document
from backend.modules.study.models import Artifact
from backend.modules.workspaces.models import Workspace

MAX_ATTEMPTS = 2  # Every attempt costs money

_QUEUE_LIMIT = timedelta(minutes=10)
_HEARTBEAT_LIMIT = timedelta(minutes=2)
_RETRY_DELAY = timedelta(minutes=1)


class ArtifactRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add(self, workspace_id: UUID, kind: str, title: str, input: dict) -> Artifact:
        artifact = Artifact(
            workspace_id=workspace_id,
            kind=kind,
            title=title,
            input=input,
            next_check_at=func.now() + _QUEUE_LIMIT,
        )
        self.session.add(artifact)
        await self.session.flush()
        return artifact

    async def get(self, artifact_id: UUID, workspace_id: UUID) -> Artifact | None:
        """Load an artifact together with its result."""
        return await self.session.scalar(
            select(Artifact)
            .where(Artifact.id == artifact_id, Artifact.workspace_id == workspace_id)
            .options(undefer(Artifact.output))
        )

    async def list_by_workspace(self, workspace_id: UUID) -> Sequence[Artifact]:
        statement = (
            select(Artifact)
            .where(Artifact.workspace_id == workspace_id)
            .order_by(Artifact.created_at.desc())
        )
        return (await self.session.scalars(statement)).all()

    async def delete(self, artifact: Artifact) -> None:
        await self.session.execute(delete(Artifact).where(Artifact.id == artifact.id))

    async def list_ready_documents(
        self, workspace_id: UUID, document_ids: Sequence[UUID] | None
    ) -> dict[UUID, str]:
        """Return the names of the documents that a skill can read, by their IDs."""
        statement = (
            select(Document.id, Document.filename)
            .where(
                Document.workspace_id == workspace_id,
                Document.parse_status == "done",
                select(Chunk.id).where(Chunk.document_id == Document.id).exists(),
            )
            .order_by(Document.created_at, Document.id)
        )
        if document_ids is not None:
            statement = statement.where(Document.id.in_(document_ids))
        return {id: filename for id, filename in await self.session.execute(statement)}

    async def list_filenames(self, artifact: Artifact) -> list[str]:
        """Return the names of its documents. Deleted ones are missing."""
        ids = artifact.input.get("document_ids") or []
        statement = (
            select(Document.filename)
            .where(Document.workspace_id == artifact.workspace_id, Document.id.in_(ids))
            .order_by(Document.created_at, Document.id)
        )
        return list(await self.session.scalars(statement))

    async def find_same(
        self, workspace_id: UUID, kind: str, document_ids: Sequence[UUID], options: dict
    ) -> Artifact | None:
        """Find one of exactly these documents and choices. A failed one comes last."""
        wanted = {str(id) for id in document_ids}
        same = [
            artifact
            for artifact in await self.list_by_workspace(workspace_id)
            if artifact.kind == kind
            and artifact.input | {"document_ids": None} == options | {"document_ids": None}
            and set(artifact.input.get("document_ids") or []) == wanted
        ]
        order = {"processing": 0, "pending": 0, "done": 1, "failed": 2}
        return min(same, key=lambda artifact: order[artifact.status], default=None)

    async def get_owner_id(self, workspace_id: UUID) -> UUID | None:
        return await self.session.scalar(
            select(Workspace.owner_id).where(Workspace.id == workspace_id)
        )

    # The job

    async def queue_again(self, artifact_id: UUID) -> bool:
        """Start over after a failure. Return False if it has not failed."""
        return await self._change(
            artifact_id,
            Artifact.status == "failed",
            status="pending",
            attempts=0,
            error_code=None,
            next_check_at=func.now() + _QUEUE_LIMIT,
        )

    async def claim(self, artifact_id: UUID) -> Artifact | None:
        """Start processing. Only one worker can win, so a duplicate job does nothing."""
        return await self.session.scalar(
            update(Artifact)
            .where(Artifact.id == artifact_id, Artifact.status == "pending")
            .values(
                status="processing",
                progress=None,
                attempts=Artifact.attempts + 1,
                next_check_at=func.now() + _HEARTBEAT_LIMIT,
            )
            .returning(Artifact)
        )

    async def heartbeat(self, artifact: Artifact) -> None:
        """Show that the worker is still alive."""
        await self._change_claimed(artifact, next_check_at=func.now() + _HEARTBEAT_LIMIT)

    async def set_progress(self, artifact: Artifact, progress: dict) -> bool:
        """Return False if the artifact was deleted or taken over."""
        return await self._change_claimed(artifact, progress=progress)

    async def finish(self, artifact: Artifact, title: str, output: dict) -> bool:
        """Store the result. Return False if the artifact was deleted or taken over."""
        return await self._change_claimed(
            artifact, status="done", title=title, output=output, progress=None, next_check_at=None
        )

    async def fail(self, artifact: Artifact, error_code: str) -> None:
        await self._change_claimed(
            artifact, status="failed", error_code=error_code, progress=None, next_check_at=None
        )

    async def retry_later(self, artifact: Artifact) -> None:
        """Wait for `requeue_stuck` to queue the artifact again."""
        await self._change_claimed(
            artifact, status="pending", progress=None, next_check_at=func.now() + _RETRY_DELAY
        )

    async def requeue_stuck(self) -> list[UUID]:
        """Return artifacts that need a new job."""
        is_late = Artifact.next_check_at < func.now()
        await self.session.execute(
            update(Artifact)
            .where(is_late, Artifact.status == "processing", Artifact.attempts >= MAX_ATTEMPTS)
            .values(
                status="failed", error_code="processing_failed", progress=None, next_check_at=None
            )
        )
        late = await self.session.scalars(
            update(Artifact)
            .where(is_late, Artifact.status.in_(["pending", "processing"]))
            .values(status="pending", progress=None, next_check_at=func.now() + _QUEUE_LIMIT)
            .returning(Artifact.id)
        )
        return list(late)

    async def _change_claimed(self, artifact: Artifact, **values: object) -> bool:
        """Change an artifact only while this attempt still owns it."""
        return await self._change(
            artifact.id,
            Artifact.status == "processing",
            Artifact.attempts == artifact.attempts,
            **values,
        )

    async def _change(self, artifact_id: UUID, *conditions, **values: object) -> bool:
        changed = await self.session.scalar(
            update(Artifact)
            .where(Artifact.id == artifact_id, *conditions)
            .values(**values)
            .returning(Artifact.id)
        )
        return changed is not None
