from uuid import uuid4

from backend.ai.rag.retrieval import RetrievedChunk, merge_rankings


def make():
    return RetrievedChunk(id=uuid4(), content="x")


def test_chunk_found_by_both_searches_ranks_first():
    shared, only_vector, only_bm25 = make(), make(), make()

    merged = merge_rankings([[only_vector, shared], [only_bm25, shared]], limit=3)

    assert merged[0] == shared
    assert len(merged) == 3


def test_limit_caps_the_number_of_results():
    ranking = [make() for _ in range(5)]

    assert merge_rankings([ranking], limit=2) == ranking[:2]
