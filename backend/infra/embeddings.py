"""Embedding model client: turns text into vectors through OpenRouter."""

from backend.core.config import get_settings
from backend.infra import openrouter

_BATCH_SIZE = 16
_DIMENSIONS = 1024  # Must match the size of the chunks.embedding column


async def embed_texts(texts: list[str]) -> tuple[list[list[float]], list[int]]:
    """Return one vector and one estimated token count per text."""
    vectors: list[list[float]] = []
    token_counts: list[int] = []
    for start in range(0, len(texts), _BATCH_SIZE):
        batch = texts[start : start + _BATCH_SIZE]
        batch_vectors, batch_tokens = await _call_embed_api(batch)
        vectors.extend(batch_vectors)
        # The API reports tokens per batch, so share them out by text length.
        total_chars = sum(len(text) for text in batch) or 1
        token_counts.extend(batch_tokens * len(text) // total_chars for text in batch)
    return vectors, token_counts


async def embed_query(text: str) -> list[float]:
    vectors, _ = await embed_texts([text])
    return vectors[0]


async def _call_embed_api(texts: list[str]) -> tuple[list[list[float]], int]:
    """Return the vectors, in the order of the texts, and the total number of tokens."""
    payload = {
        "model": get_settings().embed_model,
        "input": texts,
        "encoding_format": "float",
        "dimensions": _DIMENSIONS,
    }
    data = await openrouter.post("/embeddings", payload, timeout=60)
    items = sorted(data["data"], key=lambda item: item["index"])
    return [item["embedding"] for item in items], data.get("usage", {}).get("total_tokens", 0)
