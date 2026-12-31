from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert

from backend.core.db import SessionDep
from backend.modules.documents.models import Document
from backend.modules.workspaces.models import Workspace


class WorkspaceRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def get_or_create(self, name: str) -> Workspace:
        # ON CONFLICT keeps this safe when two requests create the same name at once.
        await self.session.execute(
            insert(Workspace).values(name=name).on_conflict_do_nothing(index_elements=["name"])
        )
        result = await self.session.execute(select(Workspace).where(Workspace.name == name))
        return result.scalar_one()

    async def resolve(self, key: str) -> Workspace | None:
        """Find a workspace by ID or by name."""
        try:
            condition = Workspace.id == UUID(key)
        except ValueError:
            condition = Workspace.name == key
        return await self.session.scalar(select(Workspace).where(condition))

    async def search(self, query: str = "") -> Sequence[Workspace]:
        statement = select(Workspace).order_by(Workspace.created_at.desc())
        if query:
            statement = statement.where(Workspace.name.icontains(query, autoescape=True))
        return (await self.session.scalars(statement)).all()

    async def delete(self, workspace_id: UUID) -> int:
        """Delete a workspace and everything in it. Return how many documents it had."""
        count = await self.session.scalar(
            select(func.count()).select_from(Document).where(Document.workspace_id == workspace_id)
        )
        await self.session.execute(delete(Workspace).where(Workspace.id == workspace_id))
        return count or 0
