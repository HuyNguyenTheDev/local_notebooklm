from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.orm import undefer

from backend.core.db import SessionDep
from backend.modules.documents.models import Chunk, Document


class DocumentRepository:
    def __init__(self, session: SessionDep) -> None:
        self.session = session

    async def add(self, workspace_id: UUID, filename: str, file_type: str) -> Document:
        document = Document(workspace_id=workspace_id, filename=filename, file_type=file_type)
        self.session.add(document)
        await self.session.flush()
        return document

    async def get(self, document_id: UUID) -> Document | None:
        """Load a document together with its full text."""
        return await self.session.scalar(
            select(Document)
            .where(Document.id == document_id)
            .options(undefer(Document.raw_text))
        )

    async def list_by_workspace(self, workspace_id: UUID) -> Sequence[Document]:
        statement = (
            select(Document)
            .where(Document.workspace_id == workspace_id)
            .order_by(Document.created_at.desc())
        )
        return (await self.session.scalars(statement)).all()

    async def update(self, document_id: UUID, **values: str) -> bool:
        result = await self.session.execute(
            update(Document).where(Document.id == document_id).values(**values)
        )
        return result.rowcount > 0

    async def rename(self, document_id: UUID, workspace_id: UUID, filename: str) -> bool:
        result = await self.session.execute(
            update(Document)
            .where(Document.id == document_id, Document.workspace_id == workspace_id)
            .values(filename=filename)
        )
        return result.rowcount > 0

    async def delete(self, document_id: UUID, workspace_id: UUID) -> bool:
        result = await self.session.execute(
            delete(Document).where(
                Document.id == document_id, Document.workspace_id == workspace_id
            )
        )
        return result.rowcount > 0

    async def list_chunks(self, document_id: UUID) -> Sequence[Chunk]:
        statement = (
            select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.chunk_index)
        )
        return (await self.session.scalars(statement)).all()

    async def replace_chunks(self, document_id: UUID, chunks: list[Chunk]) -> None:
        await self.session.execute(delete(Chunk).where(Chunk.document_id == document_id))
        self.session.add_all(chunks)
        await self.session.flush()
