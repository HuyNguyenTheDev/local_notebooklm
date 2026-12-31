"""Find the chunks that best match a question: by meaning (vector), by words (BM25), or both."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.infra import qdrant
from backend.infra.embeddings import embed_query
from backend.modules.documents.models import Chunk

logger = logging.getLogger(__name__)

SearchMode = Literal["vector", "bm25", "hybrid"]


class SearchUnavailable(Exception):
    pass


@dataclass(frozen=True)
class RetrievedChunk:
    id: UUID
    content: str


async def search_chunks(
    session: AsyncSession,
    workspace_id: UUID,
    query: str,
    keywords: str,
    mode: SearchMode,
    limit: int,
    document_ids: Sequence[UUID] | None = None,
) -> list[RetrievedChunk]:
    """Vector search uses the query, BM25 uses the keywords.

    Without document IDs, this searches the whole workspace.
    """
    embedding = None
    if mode != "bm25":
        try:
            embedding = await embed_query(query)
        except Exception as exc:
            if mode == "vector":
                raise SearchUnavailable from exc
            logger.warning("Embedding failed, using BM25 only", exc_info=True)

    try:
        chunk_ids = await qdrant.search(
            workspace_id,
            embedding=embedding,
            keywords=None if mode == "vector" else keywords,
            limit=limit,
            document_ids=document_ids,
        )
    except qdrant.SearchIndexError as exc:
        raise SearchUnavailable from exc

    # Postgres has the text. It also has the last word: chunks that were deleted there, or that
    # belong to another workspace, are never returned, whatever the index says.
    rows = await session.execute(
        select(Chunk.id, Chunk.content).where(
            Chunk.id.in_(chunk_ids), Chunk.workspace_id == workspace_id
        )
    )
    contents = {row.id: row.content for row in rows}
    return [RetrievedChunk(id, contents[id]) for id in chunk_ids if id in contents]
