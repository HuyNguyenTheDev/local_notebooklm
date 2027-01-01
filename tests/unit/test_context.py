from uuid import uuid4

from backend.ai.rag.context import build_context, truncate
from backend.ai.rag.retrieval import RetrievedChunk


def chunk(content, filename="a.md", page_start=None, page_end=None):
    return RetrievedChunk(uuid4(), content, filename, 0, page_start, page_end)


def test_chunks_are_numbered_and_whitespace_is_collapsed():
    context = build_context([chunk("a\n b"), chunk("c", "b.txt")])

    assert context == "[c1] (a.md): a b\n[c2] (b.txt): c"


def test_the_model_sees_the_pages():
    context = build_context([chunk("a", "a.pdf", 4, 4), chunk("b", "b.pdf", 4, 8)])

    assert context == "[c1] (a.pdf, page 4): a\n[c2] (b.pdf, pages 4-8): b"


def test_numbering_can_continue_from_an_earlier_search():
    assert build_context([chunk("a")], first_number=6) == "[c6] (a.md): a"


def test_context_stays_within_the_character_budget():
    context = build_context([chunk("x" * 5000)] * 10)

    assert len(context) <= 12000
    assert context.count("(a.md)") == 5


def test_truncated_text_never_exceeds_the_limit():
    assert len(truncate("x" * 100, 40)) == 40
    assert len(truncate("x" * 100, 5)) == 5
