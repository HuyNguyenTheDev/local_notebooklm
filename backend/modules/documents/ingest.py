"""Ingest pipeline: parse, chunk, embed, store. Runs after the upload response is sent."""

import asyncio
import logging
from pathlib import Path
from uuid import UUID

from backend.ai.rag.chunking import split_text
from backend.ai.rag.parsing import parse_file_async
from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra.embeddings import embed_texts
from backend.modules.documents.models import Chunk
from backend.modules.documents.repository import DocumentRepository

logger = logging.getLogger(__name__)


async def ingest_file(document_id: UUID, workspace_id: UUID, stored_path: Path) -> None:
    try:
        await _update(document_id, parse_status="processing")
        text = await parse_file_async(stored_path)
        await _update(document_id, raw_text=text)
        await _index(document_id, workspace_id, text)
    except Exception:
        logger.exception("Ingest failed for document %s", document_id)
        await _update(document_id, parse_status="failed")
    finally:
        await asyncio.to_thread(stored_path.unlink, missing_ok=True)


async def rechunk_file(document_id: UUID, workspace_id: UUID, text: str) -> None:
    """Rebuild chunks from the text that is already stored."""
    try:
        await _update(document_id, parse_status="processing")
        await _index(document_id, workspace_id, text)
    except Exception:
        logger.exception("Rechunk failed for document %s", document_id)
        await _update(document_id, parse_status="failed")


async def _index(document_id: UUID, workspace_id: UUID, text: str) -> None:
    contents = split_text(text)
    if not contents:
        raise ValueError("The document contains no readable text")

    # Embedding is slow, so finish it before opening a database transaction.
    embeddings, token_counts = await embed_texts(contents)
    embed_model = get_settings().embed_model
    chunks = [
        Chunk(
            document_id=document_id,
            workspace_id=workspace_id,
            chunk_index=index,
            content=content,
            token_count=token_count,
            embed_model=embed_model,
            embedding=embedding,
        )
        for index, (content, embedding, token_count) in enumerate(
            zip(contents, embeddings, token_counts, strict=True)
        )
    ]

    # One transaction: either every chunk is replaced and the status is "done", or nothing changes.
    async with open_session() as session, session.begin():
        documents = DocumentRepository(session)
        await documents.replace_chunks(document_id, chunks)
        await documents.update(document_id, parse_status="done")
    logger.info("Indexed document %s with %d chunks", document_id, len(chunks))


async def _update(document_id: UUID, **values: str) -> None:
    async with open_session() as session, session.begin():
        await DocumentRepository(session).update(document_id, **values)
