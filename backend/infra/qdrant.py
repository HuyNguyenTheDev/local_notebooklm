"""Search index on Qdrant: finds chunks by meaning (vectors) and by words (BM25).

Qdrant stores only IDs and vectors. The text stays in Postgres, so the index can always be rebuilt
from there. All workspaces share one collection, and every call here names the workspace.

The code uses the alias "chunks". A rebuild fills a new collection and then moves the alias to it.
"""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID, uuid4

from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import ApiException

from backend.core.config import get_settings
from backend.infra.embeddings import DIMENSIONS

ALIAS = "chunks"

_BATCH_SIZE = 100
_MIN_SIMILARITY = 0.3  # Cosine similarity. Chunks below this have nothing to do with the question.
# Taken from each kind of search before they are merged. More of them made the results worse, see
# docs/phases/phase-3-qdrant-search.md. Measure with evals/retrieval.py before changing any of this.
_CANDIDATES = 10

# Qdrant counts the words itself. Documents and questions must use the same options. The defaults
# ignore word endings and common words in English, and leave Vietnamese words as they are.
_BM25_OPTIONS = models.Bm25Config(avg_len=150)  # Words in a typical chunk


class SearchIndexError(Exception):
    pass


@dataclass(frozen=True)
class IndexEntry:
    chunk_id: UUID
    text: str
    embedding: list[float]


@lru_cache
def get_client() -> AsyncQdrantClient:
    settings = get_settings()
    return AsyncQdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key.get_secret_value() or None,
        timeout=30,
    )


async def search(
    workspace_id: UUID,
    *,
    embedding: list[float] | None,
    keywords: str | None,
    limit: int,
    document_ids: Sequence[UUID] | None = None,
) -> list[UUID]:
    """Return the IDs of the best chunks, best first. With both inputs, the results are merged.

    Without document IDs, this searches the whole workspace.
    """
    workspace = models.Filter(must=[_matches("workspace_id", workspace_id)])
    # Qdrant applies this while it searches. Filtering the results afterwards could leave nothing,
    # because better matches in other documents would already have taken all the places.
    scope = workspace
    if document_ids is not None:
        any_document = models.MatchAny(any=[str(document_id) for document_id in document_ids])
        scope = models.Filter(
            must=[
                _matches("workspace_id", workspace_id),
                models.FieldCondition(key="document_id", match=any_document),
            ]
        )
    searches = []
    if embedding is not None:
        searches.append(
            models.Prefetch(
                query=embedding,
                using="dense",
                filter=scope,
                score_threshold=_MIN_SIMILARITY,
                limit=_CANDIDATES,
            )
        )
    if keywords is not None:
        searches.append(
            models.Prefetch(
                query=_bm25(keywords),
                using="bm25",
                filter=scope,
                # How rare a word is depends on all documents of this workspace. Two or three
                # selected ones would be too few to tell.
                params=models.SearchParams(idf=models.IdfCorpusParams(corpus=workspace)),
                limit=_CANDIDATES,
            )
        )
    async with _errors():
        # Reciprocal rank fusion (RRF) uses only the positions, because the scores of the two
        # searches cannot be compared.
        result = await get_client().query_points(
            ALIAS,
            prefetch=searches,
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=False,
        )
    return [UUID(str(point.id)) for point in result.points]


async def replace_document(
    workspace_id: UUID,
    document_id: UUID,
    entries: Sequence[IndexEntry],
    collection: str = ALIAS,
) -> None:
    """Store the chunks of a document instead of the ones it had before."""
    await delete_vectors(workspace_id, document_id, collection)
    payload = {"workspace_id": str(workspace_id), "document_id": str(document_id)}
    for start in range(0, len(entries), _BATCH_SIZE):
        points = [
            models.PointStruct(
                id=str(entry.chunk_id),
                vector={"dense": entry.embedding, "bm25": _bm25(entry.text)},
                payload=payload,
            )
            for entry in entries[start : start + _BATCH_SIZE]
        ]
        async with _errors():
            await get_client().upsert(collection, points, wait=True)


async def delete_vectors(
    workspace_id: UUID, document_id: UUID | None = None, collection: str = ALIAS
) -> None:
    """Delete one document from the index, or the whole workspace."""
    conditions = [_matches("workspace_id", workspace_id)]
    if document_id is not None:
        conditions.append(_matches("document_id", document_id))
    selector = models.FilterSelector(filter=models.Filter(must=conditions))
    async with _errors():
        await get_client().delete(collection, selector, wait=True)


# Rebuilding


async def index_exists() -> bool:
    async with _errors():
        return await get_client().collection_exists(ALIAS)


async def create_collection() -> str:
    """Create an empty collection and return its name. Searches do not use it yet."""
    client, name = get_client(), f"{ALIAS}-{uuid4()}"
    async with _errors():
        await client.create_collection(
            name,
            vectors_config={
                "dense": models.VectorParams(size=DIMENSIONS, distance=models.Distance.COSINE)
            },
            sparse_vectors_config={
                "bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)
            },
            # A separate search graph for each workspace instead of one for all of them.
            hnsw_config=models.HnswConfigDiff(m=0, payload_m=16),
        )
        await client.create_payload_index(
            name,
            "workspace_id",
            models.UuidIndexParams(type=models.UuidIndexType.UUID, is_tenant=True),
        )
        await client.create_payload_index(name, "document_id", models.PayloadSchemaType.UUID)
    return name


async def switch_to(collection: str) -> None:
    """Let searches use this collection from now on, and delete the older ones."""
    client = get_client()
    async with _errors():
        await client.update_collection_aliases(
            [
                # Creating an alias that already exists moves it.
                models.CreateAliasOperation(
                    create_alias=models.CreateAlias(collection_name=collection, alias_name=ALIAS)
                )
            ]
        )
        for other in (await client.get_collections()).collections:
            if other.name.startswith(f"{ALIAS}-") and other.name != collection:
                await client.delete_collection(other.name)


async def delete_collection(collection: str) -> None:
    async with _errors():
        await get_client().delete_collection(collection)


def _matches(field: str, value: UUID) -> models.FieldCondition:
    return models.FieldCondition(key=field, match=models.MatchValue(value=str(value)))


def _bm25(text: str) -> models.Document:
    return models.Document(text=text, model="qdrant/bm25", options=_BM25_OPTIONS)


@asynccontextmanager
async def _errors() -> AsyncIterator[None]:
    try:
        yield
    except ApiException as exc:
        raise SearchIndexError(str(exc)) from exc
