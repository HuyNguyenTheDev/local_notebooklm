import pytest

from backend.ai.rag.citations import clean_citations, remove_citations


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Cats sleep [c1].", "Cats sleep [c1]."),
        ("Both [c1][c3].", "Both [c1][c3]."),
        ("Both [c1, c3].", "Both [c1][c3]."),
        ("Upper case [C2]", "Upper case [c2]"),
        ("Invented [c4].", "Invented."),
        ("Half invented [c2][c9].", "Half invented [c2]."),
        ("Zero [c0].", "Zero."),
        ("Not a citation: [1] [cat] c1 (c1)", "Not a citation: [1] [cat] c1 (c1)"),
    ],
)
def test_only_citations_with_a_source_are_kept(text, expected):
    assert clean_citations(text, source_count=3) == expected


def test_all_citations_can_be_removed():
    assert remove_citations("Cats [c1] sleep [c2, c3].\n- Dogs [c1]") == "Cats sleep.\n- Dogs"
