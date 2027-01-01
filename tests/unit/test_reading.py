import pytest

from backend.ai.rag.reading import count_passages_to_read

PASSAGES = [300, 400, 500]


@pytest.mark.parametrize(
    "start, max_tokens, expected",
    [
        (1, 800, 2),  # 300 + 400 fit, 500 more do not
        (1, 700, 2),  # Exactly the limit still fits
        (1, 699, 1),
        (1, 5000, 3),  # The whole document
        (2, 900, 2),  # Passages 2 and 3
        (3, 5000, 1),  # Only the last one is left
    ],
)
def test_reads_as_many_passages_as_fit(start, max_tokens, expected):
    assert count_passages_to_read(PASSAGES, start, max_tokens) == expected


def test_stops_at_the_first_passage_that_does_not_fit():
    # The short last passage would fit, but then the model would miss the one in the middle.
    assert count_passages_to_read([300, 900, 100], 1, 500) == 1


def test_always_reads_at_least_one_passage():
    # Otherwise the model would ask for the same passage again and never get further.
    assert count_passages_to_read([5000, 100], 1, 800) == 1


@pytest.mark.parametrize("start", [0, -1, 4, 99])
def test_reads_nothing_outside_the_document(start):
    # The model chooses this number, so it can be wrong.
    assert count_passages_to_read(PASSAGES, start, 800) == 0


def test_an_empty_document_has_nothing_to_read():
    assert count_passages_to_read([], 1, 800) == 0
