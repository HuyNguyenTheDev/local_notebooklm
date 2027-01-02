"""Find the sections of a document by the shape of its lines, in any language.

No list of words such as "Chapter" is needed: a heading is a short line that is in capitals, is
numbered, starts with "#", or repeats a pattern like "Article 5".
"""

import re
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from statistics import median
from typing import Literal

_MAX_HEADING_CHARS = 100
_MAX_HEADING_WORDS = 14
# A line on this share of the pages is a header or a footer, not content.
_REPEATED_SHARE = 0.4
_MIN_PAGES_TO_COMPARE = 4

_FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
_RULE_RE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_UNDERLINE_RE = re.compile(r"^(=+|-{3,})\s*$")
_HASH_RE = re.compile(r"^(#{1,6})\s+\S")
_BOLD_LINE_RE = re.compile(r"^\*\*[^*]{2,80}\*\*:?$")
# PDF files often use private characters (U+F000 to U+F0FF) as bullets, without a space.
_BULLET_RE = re.compile(
    r"^\s*([•▪●◦–\uf000-\uf0ff]\s*\S|[-*+]\s*[^\s*-]|\d{1,2}[.)]\s|[^\W\d_][.)]\s)"
)
_CAPTION_RE = re.compile(r"^(figure|fig|table|hình|bảng|algorithm|equation)\b", re.IGNORECASE)
_LABEL_RE = re.compile(r"^([^\W\d_]{2,12}) ([IVXLC]+|\d+)\b(.*)$")
_ROMAN_RE = re.compile(r"^[IVX]+\.\s+\S")
_LETTER_RE = re.compile(r"^([A-Z])\.\s+[A-Z]")
_NUMBER_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2})*)\.?\s+[^\W\d]")
_ADDRESS_RE = re.compile(r"\S@\w+\.\w|https?://|www\.|\w\.\w+/")


@dataclass
class Block:
    """A paragraph, a list item, a heading, a table or a block of code."""

    kind: Literal["text", "heading", "table", "code"]
    text: str
    pages: list[tuple[int, int]]  # Where each page begins in the text: (position, page)
    after_gap: bool = False  # There was a blank line before it

    def page_at(self, position: int) -> int:
        return self.pages[bisect_right(self.pages, (position, float("inf"))) - 1][1]


@dataclass
class Section:
    path: tuple[str, ...]  # The headings that lead to it, from the top
    blocks: list[Block] = field(default_factory=list)


def is_bullet(line: str) -> bool:
    return _BULLET_RE.match(line) is not None


def read_sections(pages: list[str], markdown: bool = False) -> list[Section]:
    """Split a document at its headings. Every section begins with its own headings."""
    lines = _drop_headers_and_footers(
        [page.replace("\x00", "").replace("\r", "").split("\n") for page in pages]
    )
    blocks: list[Block] = []
    for number, page in enumerate(lines, start=1):
        blocks += _read_blocks(page, number, markdown)
    headings = _HeadingFinder([block.text for block in blocks if block.kind == "text"], markdown)
    return _build_sections(_join_wrapped_lines(blocks, headings, markdown), headings)


def _drop_headers_and_footers(pages: list[list[str]]) -> list[list[str]]:
    if len(pages) < _MIN_PAGES_TO_COMPARE:
        return pages
    enough = max(3, len(pages) * _REPEATED_SHARE)
    counts = Counter(line for page in pages for line in {line.strip() for line in page})
    repeated = {line for line, count in counts.items() if len(line) > 6 and count >= enough}

    # A page number is alone on a line near the edge of the page, and grows with the pages.
    numbers: dict[int, set[int]] = defaultdict(set)  # Number minus position -> positions
    for position, page in enumerate(pages):
        filled = [line.strip() for line in page if line.strip()]
        for line in filled[:2] + filled[-2:]:
            if line.isdecimal() and len(line) <= 4:
                numbers[int(line) - position].add(position)
    numbered = {offset for offset, positions in numbers.items() if len(positions) >= enough}

    def keep(line: str, position: int) -> bool:
        text = line.strip()
        if text in repeated:
            return False
        is_number = text.isdecimal() and len(text) <= 4
        return not (is_number and int(text) - position in numbered)

    return [[line for line in page if keep(line, position)] for position, page in enumerate(pages)]


def _read_blocks(lines: list[str], page: int, markdown: bool) -> list[Block]:
    """Find code and tables, which must keep their lines. Every other line is its own block."""
    blocks: list[Block] = []
    after_gap = True
    index = 0

    def add(kind: Literal["text", "table", "code"], text: str) -> None:
        nonlocal after_gap
        blocks.append(Block(kind, text, [(0, page)], after_gap))
        after_gap = False

    if markdown and page == 1 and lines and lines[0].strip() == "---":
        end = next((i for i, line in enumerate(lines[1:40], 1) if line.strip() == "---"), None)
        if end:  # Settings before the text, such as the title and tags
            add("code", "\n".join(lines[: end + 1]))
            index = end + 1

    while index < len(lines):
        line = lines[index].rstrip()
        if fence := _FENCE_RE.match(line):
            rest = enumerate(lines[index + 1 :], index + 1)
            end = next((i for i, other in rest if other.strip().startswith(fence[1])), None)
            if end is not None:  # Otherwise it is an ordinary line
                add("code", "\n".join(other.rstrip() for other in lines[index : end + 1]))
                index = end + 1
                continue
        if line.lstrip().startswith("|"):
            end = index
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                end += 1
            add("table", "\n".join(other.strip() for other in lines[index:end]))
            index = end
            continue
        if not line.strip() or (markdown and _RULE_RE.match(line)):
            after_gap = True
        else:
            # The indentation shows which list items belong to which.
            indent = line[: len(line) - len(line.lstrip())] if markdown else ""
            text = indent + " ".join(line.split())
            following = lines[index + 1] if index + 1 < len(lines) else ""
            if markdown and text[0].isalnum() and _UNDERLINE_RE.match(following):
                text = ("# " if following[0] == "=" else "## ") + text
                index += 1
            add("text", text)
        index += 1
    return blocks


class _HeadingFinder:
    """Name the kind of a heading, such as "#2" or "label:article". Other lines have no kind."""

    def __init__(self, lines: list[str], markdown: bool) -> None:
        hashes = sum(1 for line in lines if _HASH_RE.match(line))
        # Headings with "#" are certain, so nothing has to be guessed from the shape.
        self._only_hashes = hashes >= 2 if markdown else any(line[:3] == "## " for line in lines)
        self._allow_hashes = markdown or self._only_hashes
        self._labels = Counter(
            label[1].lower()
            for line in lines
            if len(line) <= _MAX_HEADING_CHARS and (label := _LABEL_RE.match(line))
        )
        self._has_chapters = self._are_numbers_chapters(lines)

    @staticmethod
    def _are_numbers_chapters(lines: list[str]) -> bool:
        """Is "1. Something" a heading or a list item? Only a heading has much text below it."""
        starts, expected, length = [], 1, 0
        for line in lines:
            number = _NUMBER_RE.match(line)
            if number and number[1] == str(expected) and _is_short(line):
                starts.append(length)
                expected += 1
            length += len(line)
        gaps = [after - before for before, after in zip(starts, starts[1:], strict=False)]
        return len(starts) >= 3 and median(gaps) >= 400

    def kind(self, line: str) -> str | None:
        if self._allow_hashes and (hashes := _HASH_RE.match(line)):
            return f"#{len(hashes[1])}"
        if self._only_hashes:
            return "bold" if _BOLD_LINE_RE.match(line) else None
        if not _is_short(line) or _CAPTION_RE.match(line):
            return None
        label = _LABEL_RE.match(line)
        if label and label[1][0].isupper() and self._labels[label[1].lower()] >= 3:
            return f"label:{label[1].lower()}" if line[-1] not in ",;" else None
        if line[-1] in ".,;:?!" and not _is_upper(line):
            return None
        if _ROMAN_RE.match(line):
            return "roman"
        if number := _NUMBER_RE.match(line):
            depth = number[1].count(".")
            return f"number:{depth}" if depth or self._has_chapters else None
        if _LETTER_RE.match(line):
            return "letter"
        return "capitals" if _is_upper(line) and not is_bullet(line) else None


def _is_short(line: str) -> bool:
    return len(line) <= _MAX_HEADING_CHARS and len(line.split()) <= _MAX_HEADING_WORDS


def _is_upper(line: str) -> bool:
    letters = [char for char in line if char.isalpha()]
    return len(letters) >= max(4, len(line) * 0.6) and all(char.isupper() for char in letters)


def _join_wrapped_lines(
    blocks: list[Block], headings: _HeadingFinder, markdown: bool
) -> list[Block]:
    """Join the lines of a paragraph that were only broken to fit the width of the page."""
    lengths = sorted(len(block.text) for block in blocks if block.kind == "text")
    width = lengths[int(len(lengths) * 0.9)] if lengths else 0
    is_wrapped = width <= 180
    joined: list[Block] = []
    last_line = ""

    for block in blocks:
        before = joined[-1] if joined else None
        line = block.text
        if block.kind == "text" and headings.kind(line):
            block.kind = "heading"
        new_page = before is not None and before.pages[-1][1] != block.pages[0][1]
        if (
            before is None
            or block.kind != "text"
            or before.kind != "text"
            or is_bullet(line)
            or (block.after_gap and not new_page)
            or _is_address(line)
            or _is_address(last_line)
        ):
            belongs = False
        elif line[0].islower():  # The sentence goes on
            belongs = markdown or is_wrapped or new_page
        elif markdown:
            belongs = not new_page
        else:
            is_full = len(last_line) >= 0.75 * width
            belongs = is_wrapped and is_full and last_line[-1] not in ".:!?"

        if belongs and before:
            if before.text.endswith("-") and line[0].islower():
                before.text = before.text[:-1]  # A word was broken in two
            else:
                before.text += " "
            if new_page:
                before.pages.append((len(before.text), block.pages[0][1]))
            before.text += line.strip()
        else:
            joined.append(block)
        last_line = line
    return joined


def _is_address(line: str) -> bool:
    """Is it an email address or a link on its own line?"""
    return len(line.split()) <= 4 and _ADDRESS_RE.search(line) is not None


@dataclass
class _Heading:
    kind: str
    title: str
    blocks: list[Block]


def _build_sections(blocks: list[Block], finder: _HeadingFinder) -> list[Section]:
    parts: list[_Heading | Block] = []
    letter = ""  # Of the last heading like "H. Results", to tell letters from Roman numbers
    for block in blocks:
        if block.kind != "heading":
            parts.append(block)
            continue
        kind = finder.kind(block.text) or ""
        if kind in ("roman", "letter") and block.text[1] == ".":
            if kind == "letter" or (letter and ord(block.text[0]) == ord(letter) + 1):
                kind, letter = "letter", block.text[0]
        if kind == "roman":
            letter = ""
        above = parts[-1] if parts and isinstance(parts[-1], _Heading) else None
        title = re.sub(r"^#+\s+|\*\*", "", block.text).strip()
        if above and kind == "capitals" and _continues(above, finder):
            above.title += " " + title  # "CHAPTER II" and its name on the next lines
            above.blocks.append(block)
        else:
            parts.append(_Heading(kind, title, [block]))

    parents = _learn_parents([part for part in parts if isinstance(part, _Heading)], parts)
    sections = [Section(())]
    open_headings: list[_Heading] = []
    waiting: list[Block] = []  # Headings without any text yet
    for part in parts:
        if isinstance(part, _Heading):
            while open_headings and not _is_parent(open_headings[-1].kind, part.kind, parents):
                open_headings.pop()
            open_headings.append(part)
            waiting += part.blocks
            continue
        if waiting:
            sections.append(Section(tuple(heading.title for heading in open_headings), waiting))
            waiting = []
        sections[-1].blocks.append(part)
    sections[-1].blocks += waiting
    return [section for section in sections if section.blocks]


def _continues(above: _Heading, finder: _HeadingFinder) -> bool:
    """Is the line in capitals below a heading the rest of it?"""
    if len(above.title) > _MAX_HEADING_CHARS:
        return False
    if above.kind.startswith("label:"):
        label = _LABEL_RE.match(above.blocks[0].text)
        return label is not None and not label[3].strip(" .:-")
    return above.kind == "capitals" and above.title[-1] in ",-–&"


def _learn_parents(headings: list[_Heading], parts: list[_Heading | Block]) -> dict[str, set[str]]:
    """Which kind of heading stands directly below which? Guessing it would give wrong labels."""
    totals = Counter(heading.kind for heading in headings)
    pairs: Counter[tuple[str, str]] = Counter()
    for above, part in zip(parts, parts[1:], strict=False):
        if isinstance(above, _Heading) and isinstance(part, _Heading) and above.kind != part.kind:
            pairs[above.kind, part.kind] += 1
    parents: dict[str, set[str]] = defaultdict(set)
    for (above, below), count in pairs.items():
        if count > pairs[below, above] and totals[above] <= totals[below]:
            parents[below].add(above)
    return parents


def _is_parent(above: str, below: str, parents: dict[str, set[str]]) -> bool:
    if above[0] == "#":
        return below[0] != "#" or above < below
    if above.startswith("number:") and below.startswith("number:"):
        return above < below
    return above in parents[below]
