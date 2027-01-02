"""Rebuild the search index from Postgres.

Needed when the index is lost, and after changing the embedding model or the index options.
"""

import logging
from uuid import UUID

from sqlalchemy import select, update

from backend.ai.rag.chunking import searchable_text
from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra import qdrant
from backend.infra.embeddings import embed_texts
from backend.modules.documents.models import Chunk, Document

logger = logging.getLogger(__name__)


async def rebuild_index() -> int:
    """Fill a new collection, then switch to it. Searches keep working. Return the chunk count."""
    collection = await qdrant.create_collection()
    try:
        indexed: set[UUID] = set()
        count = await _index_new_documents(collection, indexed)
        await qdrant.switch_to(collection)
    except BaseException:
        await qdrant.delete_collection(collection)
        raise
    # The worker may have added documents to the old collection in the meantime.
    return count + await _index_new_documents(collection, indexed)


async def _index_new_documents(collection: str, indexed: set[UUID]) -> int:
    count = 0
    async with open_session() as session:
        rows = await session.execute(
            select(Document.id, Document.workspace_id).where(Document.parse_status == "done")
        )
        documents = rows.all()
    for document_id, workspace_id in documents:
        if document_id not in indexed:
            count += await _index_document(collection, workspace_id, document_id)
            indexed.add(document_id)
    return count


async def _index_document(collection: str, workspace_id: UUID, document_id: UUID) -> int:
    async with open_session() as session:
        statement = select(Chunk.id, Chunk.heading, Chunk.content).where(
            Chunk.document_id == document_id
        )
        chunks = (await session.execute(statement)).all()
    texts = [searchable_text(chunk.heading, chunk.content) for chunk in chunks]
    embeddings, _ = await embed_texts(texts)
    entries = [
        qdrant.IndexEntry(chunk.id, text, embedding)
        for chunk, text, embedding in zip(chunks, texts, embeddings, strict=True)
    ]
    await qdrant.replace_document(workspace_id, document_id, entries, collection)
    async with open_session() as session, session.begin():
        await session.execute(
            update(Chunk)
            .where(Chunk.document_id == document_id)
            .values(embed_model=get_settings().embed_model)
        )
    logger.info("Indexed document %s with %d chunks", document_id, len(entries))
    return len(entries)
