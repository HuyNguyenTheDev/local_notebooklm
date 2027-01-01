"""Questions that the user may want to ask next.

The model writes them at the end of its answer, between tags, because a second request would cost
more and take longer. The user must never see the tags, so they are cut off while the text arrives.
"""

import re

from backend.ai.rag.citations import remove_citations

MAX_SUGGESTIONS = 3
_MAX_CHARS = 200
_START, _END = "<next_questions>", "</next_questions>"
_LIST_MARK = re.compile(r"^(?:[-*•]|\d+[.)])\s+")


class SuggestionFilter:
    """Passes on the text of an answer as it arrives, up to the suggestions."""

    def __init__(self) -> None:
        self._waiting = ""  # May be the beginning of the tag
        self._is_hidden = False

    def feed(self, text: str) -> str:
        """Return what can be shown now."""
        if self._is_hidden:
            return ""
        text = self._waiting + text
        self._waiting = ""
        if _START in text:
            self._is_hidden = True
            return text[: text.index(_START)]
        for length in range(min(len(_START) - 1, len(text)), 0, -1):
            if _START.startswith(text[-length:]):
                self._waiting = text[-length:]
                return text[:-length]
        return text

    def finish(self) -> str:
        """Return text that looked like the beginning of the tag but was not."""
        rest, self._waiting = self._waiting, ""
        return rest


def split_suggestions(text: str) -> tuple[str, list[str]]:
    """Return the answer and the suggested questions."""
    answer, _, block = text.partition(_START)
    lines = remove_citations(block.partition(_END)[0]).splitlines()
    questions = [_LIST_MARK.sub("", line.strip()).strip() for line in lines]
    usable = [question for question in questions if question and len(question) <= _MAX_CHARS]
    return answer.rstrip(), list(dict.fromkeys(usable))[:MAX_SUGGESTIONS]
