"""Citations such as [c1] in an answer. The number is the position of the passage in the sources."""

import re

# Models sometimes combine them: [c1, c2]
_CITATION = re.compile(r"([ \t]*)\[\s*(c\d+(?:\s*[,;]\s*c\d+)*)\s*\]", re.IGNORECASE)


def clean_citations(text: str, source_count: int) -> str:
    """Write every citation as [c1][c2] and remove the ones without a source."""

    def rewrite(match: re.Match) -> str:
        numbers = [int(number) for number in re.findall(r"\d+", match[2])]
        valid = [f"[c{number}]" for number in numbers if 1 <= number <= source_count]
        return match[1] + "".join(valid) if valid else ""

    return _CITATION.sub(rewrite, text)


def cited_numbers(text: str) -> set[int]:
    codes = " ".join(match[2] for match in _CITATION.finditer(text))
    return {int(number) for number in re.findall(r"\d+", codes)}


def remove_citations(text: str) -> str:
    return clean_citations(text, source_count=0)
