from uuid import uuid4

from backend.models.chunk import ChunkSearchResult
from backend.services.vector_store import _merge_ranked_results


def make(chunk_id):
    return ChunkSearchResult(chunk_id=chunk_id, file_id=uuid4(), content="x", similarity=0.5)


def test_chunk_found_by_both_retrievers_ranks_first():
    shared, only_vector, only_bm25 = uuid4(), uuid4(), uuid4()
    vector = [make(only_vector), make(shared)]
    bm25 = [make(only_bm25), make(shared)]

    merged = _merge_ranked_results([vector, bm25], top_k=3)

    assert merged[0].chunk_id == shared
    assert len(merged) == 3


def test_top_k_limits_the_number_of_results():
    results = [make(uuid4()) for _ in range(5)]

    assert len(_merge_ranked_results([results], top_k=2)) == 2
