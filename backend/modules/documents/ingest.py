"""Ingest pipeline: download, parse, chunk, embed, store. Runs in the worker."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5

from backend.ai.rag.chunking import split_pages
from backend.ai.rag.parsing import UnreadableFile, parse_file
from backend.core.config import get_settings
from backend.core.db import open_session
from backend.infra import qdrant, storage
from backend.infra.embeddings import embed_texts
from backend.infra.usage import start_recording
from backend.modules.documents.models import Chunk, Document
from backend.modules.documents.repository import MAX_ATTEMPTS, DocumentRepository, file_key
from backend.modules.usage.service import save_ingest_usage

logger = logging.getLogger(__name__)

_HEARTBEAT_SECONDS = 30


@asynccontextmanager
async def _documents() -> AsyncIterator[DocumentRepository]:
    """One short transaction."""
    async with open_session() as session, session.begin():
        yield DocumentRepository(session)


async def ingest_document(document_id: UUID) -> None:
    """Process one document. Running this twice gives the same result as running it once."""
    async with _documents() as documents:
        document = await documents.claim(document_id)
    if document is None:
        logger.info("Skipped document %s: it is not waiting", document_id)
        return

    calls = start_recording()
    started = time.monotonic()
    usage_status = "failed"
    try:
        async with _heartbeat(document):
            pages = await _load_pages(document)
            chunks, entries = await _build_chunks(document, pages)
            async with _documents() as documents:
                saved = await documents.finish(
                    document, "\n".join(page for page in pages if page), chunks
                )
                if saved:
                    # Still inside the transaction: the document stays locked, so nobody else can
                    # index or delete it now, and it is not "done" if Qdrant fails.
                    await qdrant.replace_document(document.workspace_id, document.id, entries)
    except UnreadableFile as exc:
        logger.warning("Document %s cannot be read: %s", document_id, exc.code)
        async with _documents() as documents:
            await documents.fail(document, exc.code)
        return  # No model was called
    except Exception:
        # Most likely temporary, such as a network failure.
        logger.exception("Attempt %d failed for document %s", document.attempts, document_id)
        async with _documents() as documents:
            if document.attempts < MAX_ATTEMPTS:
                await documents.retry_later(document)
            else:
                await documents.fail(document, "processing_failed")
    else:
        usage_status = "completed"
        if saved:
            logger.info("Indexed document %s with %d chunks", document_id, len(chunks))
        else:
            logger.info("Dropped the result: document %s was deleted or restarted", document_id)

    latency_ms = round((time.monotonic() - started) * 1000)
    await save_ingest_usage(document.workspace_id, document_id, calls, latency_ms, usage_status)


@asynccontextmanager
async def _heartbeat(document: Document) -> AsyncIterator[None]:
    """Report regularly that the document is still being processed, however long it takes."""

    async def beat() -> None:
        while True:
            await asyncio.sleep(_HEARTBEAT_SECONDS)
            try:
                async with _documents() as documents:
                    await documents.heartbeat(document)
            except Exception:
                logger.warning("Heartbeat failed for document %s", document.id, exc_info=True)

    task = asyncio.create_task(beat())
    try:
        yield
    finally:
        task.cancel()


async def _load_pages(document: Document) -> list[str]:
    if document.size_bytes is None:
        # Uploaded before files were kept in storage. Only the extracted text is left.
        async with _documents() as documents:
            text = await documents.get_raw_text(document.id)
        if not text:
            raise UnreadableFile("file_missing")
        return [text]

    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "original"
        await storage.download(file_key(document), path)
        return await parse_file(path, document.file_type)


async def _build_chunks(
    document: Document, pages: list[str]
) -> tuple[list[Chunk], list[qdrant.IndexEntry]]:
    """Return the rows for Postgres and the entries for the search index."""
    # Splitting a long document keeps the CPU busy, so it must not block the heartbeat.
    parts = await asyncio.to_thread(split_pages, pages)
    if not parts:
        raise UnreadableFile("no_text")
    embeddings, token_counts = await embed_texts([part.content for part in parts])
    has_pages = document.file_type == "pdf" and document.size_bytes is not None
    embed_model = get_settings().embed_model
    chunks = [
        Chunk(
            # The same ID every time, so saved chat messages keep pointing to their sources.
            id=uuid5(document.id, str(index)),
            document_id=document.id,
            workspace_id=document.workspace_id,
            chunk_index=index,
            content=part.content,
            page_start=part.page_start if has_pages else None,
            page_end=part.page_end if has_pages else None,
            token_count=token_count,
            embed_model=embed_model,
        )
        for index, (part, token_count) in enumerate(zip(parts, token_counts, strict=True))
    ]
    entries = [
        qdrant.IndexEntry(chunk.id, chunk.content, embedding)
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    ]
    return chunks, entries
