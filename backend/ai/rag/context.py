"""Turn retrieved chunks into text of a limited length for the model."""

_MAX_CONTEXT_CHARS = 12000
_MAX_CHUNK_CHARS = 2500


def build_context(chunks: list[str], first_number: int = 1) -> str:
    """Join chunks into numbered passages without exceeding the context budget."""
    parts: list[str] = []
    remaining = _MAX_CONTEXT_CHARS
    for number, chunk in enumerate(chunks, start=first_number):
        label = f"[Chunk {number}]: "
        budget = min(_MAX_CHUNK_CHARS, remaining - len(label))
        if budget <= 0:
            break
        part = label + truncate(chunk, budget)
        parts.append(part)
        remaining -= len(part) + 1  # The newline that joins the parts
    return "\n".join(parts)


def truncate(text: str, max_chars: int) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return cleaned
    suffix = "... [truncated]"
    if max_chars <= len(suffix):
        return cleaned[:max_chars]
    return cleaned[: max_chars - len(suffix)].rstrip() + suffix
