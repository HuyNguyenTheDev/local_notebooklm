import pytest

from evals.metrics import recall_at_k, reciprocal_rank

RESULTS = [{("a.md", 1)}, {("a.md", 2), ("a.md", 3)}, {("b.md", 1)}]


@pytest.mark.parametrize(
    "relevant, k, recall",
    [
        ({("a.md", 1)}, 1, 1),
        ({("a.md", 3)}, 1, 0),
        ({("a.md", 3), ("b.md", 1)}, 2, 0.5),
        ({("b.md", 2)}, 3, 0),
    ],
)
def test_recall_counts_the_pages_in_the_first_results(relevant, k, recall):
    assert recall_at_k(RESULTS, relevant, k) == recall


@pytest.mark.parametrize("relevant, rank", [({("a.md", 1)}, 1), ({("b.md", 1)}, 1 / 3)])
def test_reciprocal_rank_uses_the_first_relevant_result(relevant, rank):
    assert reciprocal_rank(RESULTS, relevant) == rank


def test_reciprocal_rank_is_zero_without_a_relevant_result():
    assert reciprocal_rank(RESULTS, {("c.md", 1)}) == 0
