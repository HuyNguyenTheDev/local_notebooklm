"""Divide documents into sections that a model can read one at a time. No AI is needed for this."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby
from uuid import UUID

from sqlalchemy import func, select

from backend.ai.rag.context import build_reading, quote
from backend.ai.rag.retrieval import RetrievedChunk, load_chunks
from backend.core.db import open_session
from backend.modules.documents.models import Chunk, Document

# A model notices more in a short text, so sections are short as long as there are not too many.
_SECTION_TOKENS = 4_000
_MAX_SECTIONS = 50
# A request of 100,000 tokens or more costs five times as much per token. The stored counts come
# from the embedding model. For Vietnamese text, the chat model counted 2.3 times as many.
_MAX_SECTION_TOKENS = 40_000


@dataclass(frozen=True)
class Passage:
    id: UUID
    tokens: int


async def list_passages(
    workspace_id: UUID, document_ids: Sequence[UUID] | None
) -> list[list[Passage]]:
    """Return the passages of every document that is ready, in reading order."""
    # Documents from before tokens were counted have no count.
    tokens = func.coalesce(Chunk.token_count, func.char_length(Chunk.content) / 4)
    statement = (
        select(Chunk.document_id, Chunk.id, tokens)
        .join(Document, Document.id == Chunk.document_id)
        .where(Document.workspace_id == workspace_id, Document.parse_status == "done")
        .order_by(Document.created_at, Document.id, Chunk.chunk_index)
    )
    if document_ids is not None:
        statement = statement.where(Document.id.in_(document_ids))
    async with open_session() as session:
        rows = (await session.execute(statement)).all()
    return [
        [Passage(id, tokens) for _, id, tokens in group]
        for _, group in groupby(rows, key=lambda row: row[0])
    ]


def divide(
    documents: Sequence[Sequence[Passage]], *, max_sections: int | None = _MAX_SECTIONS
) -> list[list[Passage]]:
    """Divide all passages into sections of neighbours. Nothing is left out.

    The sections of a large workspace are longer, unless `max_sections` is None. Short documents
    can share a section.
    """
    passages = [passage for document in documents for passage in document]
    total = sum(passage.tokens for passage in passages)
    limit = _SECTION_TOKENS
    if max_sections is not None:
        limit = min(max(limit, total // max_sections), _MAX_SECTION_TOKENS)
    sections: list[list[Passage]] = []
    size = 0
    for passage in passages:
        if sections and size + passage.tokens <= limit:
            sections[-1].append(passage)
            size += passage.tokens
        else:
            sections.append([passage])
            size = passage.tokens
    return sections


async def describe_section(
    workspace_id: UUID, section: Sequence[Passage]
) -> tuple[str, list[RetrievedChunk]]:
    """Return the text for the model, and its passages. The code [c1] is the first of them."""
    async with open_session() as session:
        found = await load_chunks(session, workspace_id, [passage.id for passage in section])
    chunks = [found[passage.id] for passage in section if passage.id in found]
    parts = []
    number = 1
    for filename, group in groupby(chunks, key=lambda chunk: chunk.filename):
        passages = list(group)
        parts.append(f"Document: {quote(filename, 200)}")
        parts.append(build_reading(passages, number))
        number += len(passages)
    return "\n".join(parts), chunks
