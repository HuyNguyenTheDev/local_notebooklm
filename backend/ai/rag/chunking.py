"""Split a document into chunks that follow its sections (at most about CHUNK_SIZE characters).

A section that is too long is cut between its parts, and short neighbours are put together. Every
chunk knows the headings above it, because its text alone often does not say what it is about.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from backend.ai.rag.structure import Block, Section, is_bullet, read_sections
from backend.core.config import get_settings

_MAX_HEADING_CHARS = 300
_SHORT = 1 / 2  # Chunks below this share of the limit are put together with a neighbour
_SENTENCE_RE = re.compile(r"\S.*?(?:[.!?;](?=\s)|$)", re.DOTALL)


@dataclass(frozen=True)
class TextChunk:
    content: str
    heading: str  # Such as "Chapter 2 > Article 5". Empty if the document has no headings.
    page_start: int  # The first page is 1
    page_end: int


@dataclass
class _Draft:
    """A chunk while it is being put together."""

    path: tuple[str, ...]
    blocks: list[Block]
    paths: list[tuple[str, ...]]

    @property
    def size(self) -> int:
        return len(_join(self.blocks))


def split_pages(pages: list[str], markdown: bool = False) -> list[TextChunk]:
    """Split the whole text, so a chunk can continue on the next page, and note its pages."""
    limit = max(256, get_settings().chunk_size)
    drafts = [
        draft
        for section in read_sections(pages, markdown)
        for draft in _split_section(section, limit)
    ]
    return [
        TextChunk(
            content=_join(draft.blocks),
            heading=_describe(draft.paths),
            page_start=draft.blocks[0].pages[0][1],
            page_end=draft.blocks[-1].pages[-1][1],
        )
        for draft in _merge_short(drafts, limit)
    ]


def searchable_text(heading: str | None, content: str) -> str:
    """What the search index knows about a chunk. The headings are often what people ask for."""
    return f"{heading}\n{content}" if heading else content


def _join(blocks: list[Block]) -> str:
    text = blocks[0].text
    for block in blocks[1:]:
        text += ("\n\n" if block.after_gap else "\n") + block.text
    return text


def _split_section(section: Section, limit: int) -> Iterator[_Draft]:
    # Keeping a whole section together is worth a little extra length.
    if len(_join(section.blocks)) <= limit * 1.1:
        yield _Draft(section.path, section.blocks, [section.path])
        return

    current: list[Block] = []
    title = ""  # Of the part that the current chunk begins with

    def finish() -> _Draft:
        path = (*section.path, title) if title else section.path
        return _Draft(section.path, current, [path])

    for part in _split_into_parts(section.blocks):
        # A new part begins a new chunk if it does not fit, unless that leaves a tiny one.
        size = len(_join(current)) if current else 0
        if size >= limit * _SHORT and size + len(_join(part)) > limit:
            yield finish()
            current = []
        if not current:
            title = _find_title(part)
            if len(_join(part)) <= limit * 1.1:
                current = list(part)
                continue
        for block in part:
            room = limit - len(_join(current)) - 2 if current else limit
            # Headings alone say nothing, so they take the beginning of the next text along.
            only_headings = all(other.kind == "heading" for other in current)
            fills = len(block.text) > limit and room >= limit * _SHORT
            for piece in _cut(block, room if fills or only_headings else limit, limit):
                if not only_headings and len(_join([*current, piece])) > limit:
                    # "Such as:" belongs to what follows.
                    ends_open = len(current) > 1 and current[-1].text.endswith(":")
                    intro = [current.pop()] if ends_open and len(current[-1].text) < 160 else []
                    yield finish()
                    current = intro
                    title = _find_title(part)
                current.append(piece)
                only_headings = piece.kind == "heading" and only_headings
    if current:
        yield finish()


def _split_into_parts(blocks: list[Block]) -> list[list[Block]]:
    """A short line right after a list begins something new, such as the next job in a CV."""
    parts: list[list[Block]] = [[]]
    after_list = False
    for block in blocks:
        in_list = block.kind == "text" and is_bullet(block.text)
        if after_list and block.kind == "text" and not in_list and len(block.text) <= 100:
            parts.append([])
        parts[-1].append(block)
        after_list = in_list
    return parts


def _find_title(part: list[Block]) -> str:
    """The short line above a list names it."""
    texts = [block for block in part if block.kind != "heading"]
    if not texts or texts[0].kind != "text" or not any(is_bullet(text.text) for text in texts):
        return ""
    title = texts[0].text
    is_title = title[0].isupper() and len(title) <= 100 and not is_bullet(title)
    return title.rstrip(" :") if is_title and title[-1] not in ".;?!" else ""


def _cut(block: Block, first: int, limit: int) -> list[Block]:
    """Cut a block that is too long: between rows, lines or sentences, and only then words."""
    if len(block.text) <= limit:
        return [block]
    if block.kind in ("table", "code"):
        lines = block.text.split("\n")
        # Without its first row, nobody knows what the columns mean.
        head = lines[:2] if block.kind == "table" else lines[:1]
        tail = lines[-1:] if block.kind == "code" else []
        room = max(1, first - len("\n".join(head + tail)) - 2)
        rows = [
            row[start : start + room]
            for row in lines[len(head) : len(lines) - len(tail)]
            for start in range(0, max(1, len(row)), room)
        ]
        groups = [[]]
        for row in rows:
            if groups[-1] and len("\n".join([*groups[-1], row])) > room:
                groups.append([])
            groups[-1].append(row)
        return [
            Block(block.kind, "\n".join(head + group + tail), block.pages, block.after_gap)
            for group in groups
        ]

    pieces, start, end, room = [], 0, 0, first
    for next_start, next_end in _find_cuts(block.text, min(first, limit)):
        if end and next_end - start > room:
            pieces.append(_slice(block, start, end))
            start, room = next_start, limit
        end = next_end
    return [*pieces, _slice(block, start, end)]


def _find_cuts(text: str, limit: int) -> Iterator[tuple[int, int]]:
    """Return the sentences. One that is too long is returned word by word."""
    for sentence in _SENTENCE_RE.finditer(text):
        if len(sentence[0]) <= limit:
            yield sentence.span()
            continue
        for word in re.finditer(r"\S+", sentence[0]):
            for start in range(word.start(), word.end(), limit):
                end = min(start + limit, word.end())
                yield sentence.start() + start, sentence.start() + end


def _slice(block: Block, start: int, end: int) -> Block:
    later = [(offset - start, page) for offset, page in block.pages if start < offset < end]
    pages = [(0, block.page_at(start)), *later]
    return Block(block.kind, block.text[start:end], pages, block.after_gap and start == 0)


def _merge_short(drafts: list[_Draft], limit: int) -> list[_Draft]:
    """Put short chunks together with a neighbour of the same level, and tiny ones with any."""
    merged: list[_Draft] = []
    for draft in drafts:
        before = merged[-1] if merged else None
        if before:
            size = before.size + draft.size + 2
            shorter = min(before.size, draft.size)
            is_near = (
                before.path[:-1] == draft.path[:-1] or draft.path[: len(before.path)] == before.path
            )
            if (size <= limit and shorter < limit * _SHORT and is_near) or (
                size <= limit * 1.1 and shorter < limit // 8
            ):
                before.blocks = before.blocks + draft.blocks
                before.paths += draft.paths
                continue
        merged.append(draft)
    return merged


def _describe(paths: list[tuple[str, ...]]) -> str:
    """Write the headings of a chunk. A heading that contains all the others is enough."""
    names: list[str] = []
    for path in paths:
        name = " > ".join(path)
        if name and not any(name == other or name.startswith(f"{other} > ") for other in names):
            names.append(name)
    text = " | ".join(names)
    if len(text) <= _MAX_HEADING_CHARS:
        return text
    return text[: _MAX_HEADING_CHARS - 1].rstrip() + "…"
