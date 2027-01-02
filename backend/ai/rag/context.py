"""Turn retrieved chunks into text of a limited length for the model."""

from collections.abc import Sequence
from itertools import groupby

from backend.ai.rag.citations import remove_citations
from backend.ai.rag.retrieval import RetrievedChunk

_MAX_CONTEXT_CHARS = 12000
_MAX_CHUNK_CHARS = 2500
_MAX_HEADING_CHARS = 200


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
    """Join passages of one document. What would repeat every time is left out."""
    parts = []
    heading = None
    for number, chunk in enumerate(chunks, start=first_number):
        places = [_describe_pages(chunk)] if chunk.page_start else []
        if chunk.heading and chunk.heading != heading:
            places.append(_describe_heading(chunk.heading))
        heading = chunk.heading
        place = f" ({', '.join(places)})" if places else ""
        parts.append(f"[c{number}]{place}: {quote(chunk.content, _MAX_CHUNK_CHARS)}")
    return "\n".join(parts)


def build_memory(chunks: Sequence[RetrievedChunk]) -> str:
    """Join passages from an earlier question. They are sorted by document and place."""
    parts = []
    number = 1
    for filename, group in groupby(chunks, key=lambda chunk: chunk.filename):
        passages = list(group)
        places = _describe_places([chunk.chunk_index + 1 for chunk in passages])
        parts.append(f"Passages {places} from {quote(filename, 200)}:")
        parts.append(build_reading(passages, number))
        number += len(passages)
    return "\n".join(parts)


def _describe_places(places: Sequence[int]) -> str:
    """Write 1, 2, 3, 7 as "1-3, 7"."""
    ranges: list[list[int]] = []
    for place in places:
        if ranges and place == ranges[-1][1] + 1:
            ranges[-1][1] = place
        else:
            ranges.append([place, place])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in ranges)


def _describe_source(chunk: RetrievedChunk) -> str:
    places = [quote(chunk.filename, 200)]
    if chunk.page_start:
        places.append(_describe_pages(chunk))
    if chunk.heading:
        places.append(_describe_heading(chunk.heading))
    return ", ".join(places)


def _describe_heading(heading: str) -> str:
    return f"section: {quote(heading, _MAX_HEADING_CHARS)}"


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
