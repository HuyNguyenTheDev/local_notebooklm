from backend.ai.rag.context import build_context, truncate


def test_chunks_are_numbered_and_whitespace_is_collapsed():
    assert build_context(["a\n b", "c"]) == "[Chunk 1]: a b\n[Chunk 2]: c"


def test_numbering_can_continue_from_an_earlier_search():
    assert build_context(["a"], first_number=6) == "[Chunk 6]: a"


def test_context_stays_within_the_character_budget():
    context = build_context(["x" * 5000] * 10)

    assert len(context) <= 12000
    assert context.count("[Chunk ") == 5


def test_truncated_text_never_exceeds_the_limit():
    assert len(truncate("x" * 100, 40)) == 40
    assert len(truncate("x" * 100, 5)) == 5
