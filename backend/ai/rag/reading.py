"""Decide how much of a document the model gets when it reads one from start to end."""

from collections.abc import Sequence


def count_passages_to_read(token_counts: Sequence[int], start: int, max_tokens: int) -> int:
    """Return how many passages to read, beginning with passage number `start`.

    `token_counts` has the length of every passage in the document. The first passage is number 1.
    The passages must fit in `max_tokens` together, and none may be skipped.
    """
    if not 1 <= start <= len(token_counts):
        return 0
    total = count = 0
    for tokens in token_counts[start - 1 :]:
        total += tokens
        # Always read the first one. Otherwise the model would ask for it again and again.
        if count and total > max_tokens:
            break
        count += 1
    return count
