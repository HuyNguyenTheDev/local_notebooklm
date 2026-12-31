"""How good is a list of search results? Every page has to be named like (document, page)."""

Page = tuple[str, int]


def recall_at_k(results: list[set[Page]], relevant: set[Page], k: int) -> float:
    """The share of the relevant pages that the first k results cover."""
    covered = set().union(*results[:k])
    return len(covered & relevant) / len(relevant)


def reciprocal_rank(results: list[set[Page]], relevant: set[Page]) -> float:
    """1 if the first result is relevant, 1/2 if the second one is, and so on. 0 if none is."""
    return next((1 / rank for rank, pages in enumerate(results, 1) if pages & relevant), 0.0)
