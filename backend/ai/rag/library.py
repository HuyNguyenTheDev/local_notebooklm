"""The documents that one question may use.

The workspace and the selected documents are fixed when the library is created. The model only
chooses search words and document numbers, so it cannot reach anything else, even if a document
tells it to.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select

from backend.ai.rag.reading import count_passages_to_read
from backend.ai.rag.retrieval import RetrievedChunk, SearchMode, load_chunks, search_chunks
from backend.core.db import open_session
from backend.modules.documents.models import Chunk, Document

_TOP_K = 5
# About 110 passages. The chat model counts about 1.5 times as many tokens in Vietnamese text as
# the embedding model, whose count is stored.
_MAX_READ_TOKENS = 25_000


@dataclass(frozen=True)
class LibraryDocument:
    id: UUID
    filename: str
    passage_count: int


class Library:
    def __init__(
        self, workspace_id: UUID, search_mode: SearchMode, document_ids: Sequence[UUID] | None
    ) -> None:
        """Without document IDs, the library has every document of the workspace."""
        self._workspace_id = workspace_id
        self._search_mode = search_mode
        self._document_ids = document_ids
        self._documents: list[LibraryDocument] | None = None

    async def search(self, query: str, keywords: str) -> list[RetrievedChunk]:
        async with open_session() as session:
            return await search_chunks(
                session,
                self._workspace_id,
                query,
                keywords,
                self._search_mode,
                _TOP_K,
                self._document_ids,
            )

    async def list_documents(self) -> list[LibraryDocument]:
        """Loaded once, because the model refers to a document by its place in this list."""
        if self._documents is None:
            statement = (
                select(Document.id, Document.filename, func.count(Chunk.id))
                .join(Chunk, Chunk.document_id == Document.id)
                .where(Document.workspace_id == self._workspace_id, Document.parse_status == "done")
                .group_by(Document.id)
                .order_by(Document.created_at, Document.id)
            )
            if self._document_ids is not None:
                statement = statement.where(Document.id.in_(self._document_ids))
            async with open_session() as session:
                rows = await session.execute(statement)
            self._documents = [LibraryDocument(*row) for row in rows]
        return self._documents

    async def load(self, passage_ids: Sequence[UUID]) -> list[RetrievedChunk]:
        """Return the passages that still exist, in documents that this question may use."""
        statement = select(Chunk.id).where(Chunk.id.in_(passage_ids))
        if self._document_ids is not None:
            statement = statement.where(Chunk.document_id.in_(self._document_ids))
        async with open_session() as session:
            allowed = (await session.scalars(statement)).all()
            chunks = await load_chunks(session, self._workspace_id, allowed)
        return sorted(chunks.values(), key=lambda chunk: (chunk.filename, chunk.chunk_index))

    async def read(self, document: LibraryDocument, start: int) -> list[RetrievedChunk]:
        """Return the passages from number `start` on, as many as fit in one reading."""
        # Documents from before tokens were counted have no count.
        tokens = func.coalesce(Chunk.token_count, func.char_length(Chunk.content) / 4)
        async with open_session() as session:
            rows = await session.execute(
                select(Chunk.id, tokens)
                .where(Chunk.document_id == document.id, Chunk.workspace_id == self._workspace_id)
                .order_by(Chunk.chunk_index)
            )
            passages = rows.all()
            count = count_passages_to_read([row[1] for row in passages], start, _MAX_READ_TOKENS)
            ids = [row[0] for row in passages[start - 1 : start - 1 + count]] if count else []
            chunks = await load_chunks(session, self._workspace_id, ids)
        return [chunks[id] for id in ids if id in chunks]
