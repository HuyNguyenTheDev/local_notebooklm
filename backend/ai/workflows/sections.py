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

_MAX_SECTION_TOKENS = 4_000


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


def divide(documents: Sequence[Sequence[Passage]], max_tokens: int) -> list[list[Passage]]:
    """Divide the documents into sections, which together have about `max_tokens` at most.

    If there is more than that, every document still gets a place. Longer documents get more, and
    what is read of them is spread from the beginning to the end.
    """
    documents = [document for document in documents if document]
    if sum(passage.tokens for document in documents for passage in document) <= max_tokens:
        blocks = [[passage] for document in documents for passage in document]
    else:
        block_tokens = min(_MAX_SECTION_TOKENS, max_tokens // len(documents))
        divided = [_join([[p] for p in document], block_tokens) for document in documents]
        counts = _share([len(parts) for parts in divided], max_tokens // block_tokens)
        blocks = [
            block
            for parts, count in zip(divided, counts, strict=True)
            for block in _spread(parts, count)
        ]
    # Short documents can share a section, so there are fewer calls to the model.
    return _join(blocks, _MAX_SECTION_TOKENS)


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


def _join(blocks: Sequence[Sequence[Passage]], max_tokens: int) -> list[list[Passage]]:
    """Join neighbours as long as they fit. A block that is too long stays alone."""
    joined: list[list[Passage]] = []
    size = 0
    for block in blocks:
        tokens = sum(passage.tokens for passage in block)
        if joined and size + tokens <= max_tokens:
            joined[-1].extend(block)
            size += tokens
        else:
            joined.append(list(block))
            size = tokens
    return joined


def _share(sizes: Sequence[int], places: int) -> list[int]:
    """Give every document one place, and each further place to the one with the most unread."""
    shares = [1] * len(sizes)
    for _ in range(places - len(sizes)):
        unfinished = [i for i, size in enumerate(sizes) if shares[i] < size]
        if not unfinished:
            break
        shares[max(unfinished, key=lambda i: sizes[i] / shares[i])] += 1
    return shares


def _spread(blocks: Sequence[list[Passage]], count: int) -> list[list[Passage]]:
    """Choose blocks at equal distances, including the first and the last one."""
    if count == 1:
        return [blocks[0]]
    return [blocks[round(i * (len(blocks) - 1) / (count - 1))] for i in range(count)]
