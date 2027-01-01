"""Turn retrieved chunks into text of a limited length for the model."""

from collections.abc import Sequence

from backend.ai.rag.citations import remove_citations
from backend.ai.rag.retrieval import RetrievedChunk

_MAX_CONTEXT_CHARS = 12000
_MAX_CHUNK_CHARS = 2500


def build_context(chunks: Sequence[RetrievedChunk], first_number: int = 1) -> str:
    """Join chunks into passages that can be cited, without exceeding the context budget."""
    parts: list[str] = []
    remaining = _MAX_CONTEXT_CHARS
    for number, chunk in enumerate(chunks, start=first_number):
        label = f"[c{number}] ({_describe_source(chunk)}): "
        budget = min(_MAX_CHUNK_CHARS, remaining - len(label))
        if budget <= 0:
            break
        part = label + quote(chunk.content, budget)
        parts.append(part)
        remaining -= len(part) + 1  # The newline that joins the parts
    return "\n".join(parts)


def build_reading(chunks: Sequence[RetrievedChunk], first_number: int) -> str:
    """Join passages of one document. Its name is left out, because it would repeat every time."""
    parts = []
    for number, chunk in enumerate(chunks, start=first_number):
        pages = f" ({_describe_pages(chunk)})" if chunk.page_start else ""
        parts.append(f"[c{number}]{pages}: {quote(chunk.content, _MAX_CHUNK_CHARS)}")
    return "\n".join(parts)


def _describe_source(chunk: RetrievedChunk) -> str:
    name = quote(chunk.filename, 200)
    return f"{name}, {_describe_pages(chunk)}" if chunk.page_start else name


def _describe_pages(chunk: RetrievedChunk) -> str:
    if chunk.page_start == chunk.page_end:
        return f"page {chunk.page_start}"
    return f"pages {chunk.page_start}-{chunk.page_end}"


def quote(text: str, max_chars: int) -> str:
    """Prepare text from a document. Codes in it are removed, so it cannot pose as a source."""
    return truncate(remove_citations(text), max_chars)


def truncate(text: str, max_chars: int) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    suffix = "... [truncated]"
    if max_chars <= len(suffix):
        return cleaned[:max_chars]
    return cleaned[: max_chars - len(suffix)].rstrip() + suffix
