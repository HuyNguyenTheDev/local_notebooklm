"""Find the chunks that best match a question: vector, BM25, or both combined."""

import logging
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.infra.embeddings import embed_query
from backend.modules.documents.models import Chunk

logger = logging.getLogger(__name__)

SearchMode = Literal["vector", "bm25", "hybrid"]

_MIN_SIMILARITY = 0.3
_RRF_K = 60

# Standard BM25 with k1 = 1.2 and b = 0.75. Chunk length is its number of distinct terms.
_BM25_QUERY = text("""
WITH query_terms AS (
    SELECT unnest(tsvector_to_array(to_tsvector('english', :query))) AS term
),
corpus AS (
    SELECT count(*) AS total, avg(length(search_vector)) AS avg_length
    FROM chunks
    WHERE workspace_id = :workspace_id
),
matches AS (
    SELECT
        c.id,
        length(c.search_vector) AS chunk_length,
        t.lexeme AS term,
        cardinality(t.positions) AS frequency
    FROM chunks c
    CROSS JOIN LATERAL unnest(c.search_vector) AS t
    JOIN query_terms q ON q.term = t.lexeme
    WHERE c.workspace_id = :workspace_id
),
term_counts AS (
    SELECT term, count(*) AS chunks_with_term FROM matches GROUP BY term
),
scores AS (
    SELECT
        m.id,
        sum(
            ln(1 + (corpus.total - tc.chunks_with_term + 0.5) / (tc.chunks_with_term + 0.5))
            * m.frequency * 2.2
            / (m.frequency + 1.2 * (0.25 + 0.75 * m.chunk_length / corpus.avg_length))
        ) AS score
    FROM matches m
    JOIN term_counts tc USING (term)
    CROSS JOIN corpus
    GROUP BY m.id
)
SELECT c.id, c.content
FROM scores
JOIN chunks c USING (id)
ORDER BY scores.score DESC, c.id
LIMIT :limit
""")


class EmbeddingUnavailable(Exception):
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
) -> list[RetrievedChunk]:
    """Vector search uses the query, BM25 uses the keywords."""
    # Finish the network call first, so no database connection is held while it runs.
    embedding = None
    if mode != "bm25":
        try:
            embedding = await embed_query(query)
        except Exception as exc:
            if mode == "vector":
                raise EmbeddingUnavailable from exc
            logger.warning("Embedding failed, using BM25 only", exc_info=True)

    # Hybrid takes extra candidates from each search before merging them.
    candidates = limit * 2 if mode == "hybrid" else limit
    rankings = []
    if embedding is not None:
        rankings.append(await _vector_search(session, workspace_id, embedding, candidates))
    if mode != "vector":
        rankings.append(await _bm25_search(session, workspace_id, keywords, candidates))
    return merge_rankings(rankings, limit)


def merge_rankings(rankings: list[list[RetrievedChunk]], limit: int) -> list[RetrievedChunk]:
    """Combine rankings with reciprocal rank fusion (RRF)."""
    scores: dict[UUID, float] = {}
    chunks: dict[UUID, RetrievedChunk] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            chunks[chunk.id] = chunk
            scores[chunk.id] = scores.get(chunk.id, 0) + 1 / (_RRF_K + rank)
    best = sorted(scores, key=scores.__getitem__, reverse=True)
    return [chunks[chunk_id] for chunk_id in best[:limit]]


async def _vector_search(
    session: AsyncSession, workspace_id: UUID, embedding: list[float], limit: int
) -> list[RetrievedChunk]:
    distance = Chunk.embedding.cosine_distance(embedding)
    rows = await session.execute(
        select(Chunk.id, Chunk.content)
        .where(Chunk.workspace_id == workspace_id, distance < 1 - _MIN_SIMILARITY)
        .order_by(distance)
        .limit(limit)
    )
    return [RetrievedChunk(row.id, row.content) for row in rows]


async def _bm25_search(
    session: AsyncSession, workspace_id: UUID, keywords: str, limit: int
) -> list[RetrievedChunk]:
    rows = await session.execute(
        _BM25_QUERY, {"query": keywords, "workspace_id": workspace_id, "limit": limit}
    )
    return [RetrievedChunk(row.id, row.content) for row in rows]
