from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import Row, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from backend.core.db import SessionDep
from backend.modules.documents.models import Document
from backend.modules.workspaces.models import Workspace


class WorkspaceRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add(self, owner_id: UUID, name: str) -> Workspace | None:
        """Create a workspace. Return None if the owner already uses this name."""
        return await self.session.scalar(
            insert(Workspace)
            .values(owner_id=owner_id, name=name)
            .on_conflict_do_nothing(index_elements=["owner_id", "name"])
            .returning(Workspace)
        )

    async def get(self, workspace_id: UUID, owner_id: UUID) -> Workspace | None:
        return await self.session.scalar(
            select(Workspace).where(Workspace.id == workspace_id, Workspace.owner_id == owner_id)
        )

    async def list_by_owner(self, owner_id: UUID, query: str = "") -> Sequence[Row]:
        """Return the id, name, creation time and number of documents of each workspace."""
        document_count = (
            select(func.count())
            .where(Document.workspace_id == Workspace.id)
            .correlate(Workspace)
            .scalar_subquery()
            .label("document_count")
        )
        statement = (
            select(Workspace.id, Workspace.name, Workspace.created_at, document_count)
            .where(Workspace.owner_id == owner_id)
            .order_by(Workspace.created_at.desc())
        )
        if query:
            statement = statement.where(Workspace.name.icontains(query, autoescape=True))
        return (await self.session.execute(statement)).all()

    async def delete(self, workspace_id: UUID) -> None:
        """Delete a workspace and everything in it."""
        await self.session.execute(delete(Workspace).where(Workspace.id == workspace_id))
