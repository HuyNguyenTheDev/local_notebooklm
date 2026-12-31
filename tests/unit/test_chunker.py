from pathlib import Path

import pytest

from backend.ai.rag.chunking import normalize_text_for_chunking, split_pages

FIXTURE = Path(__file__).parents[1] / "fixtures" / "efficientnet_extract.txt"


@pytest.mark.parametrize("text", ["", "   ", "\n\n"])
def test_blank_text_produces_no_chunks(text):
    assert split_pages([text]) == []


def test_word_hyphenated_across_lines_is_rejoined():
    assert normalize_text_for_chunking("we sys-\ntematically study") == "we systematically study"


def test_blank_line_keeps_paragraphs_separate():
    assert normalize_text_for_chunking("first part\n\nsecond part") == "first part\n\nsecond part"


def test_null_characters_are_removed():
    assert "\x00" not in normalize_text_for_chunking("abc\x00def")


def test_real_pdf_text_is_split_without_losing_the_start_or_end():
    chunks = split_pages([FIXTURE.read_text(encoding="utf-8")])

    assert len(chunks) > 10
    assert all(chunk.content.strip() for chunk in chunks)
    assert "Rethinking Model Scaling" in chunks[0].content
    assert "log-scale" in chunks[-1].content
    assert {(chunk.page_start, chunk.page_end) for chunk in chunks} == {(1, 1)}


def test_chunks_know_their_pages():
    pages = [" ".join(f"p{page}w{word}" for word in range(400)) for page in (1, 2, 4)]
    pages.insert(2, "")  # For example a page with only a picture

    chunks = split_pages(pages)

    assert chunks[0].page_start == 1
    assert chunks[-1].page_end == 4
    assert 3 not in {chunk.page_start for chunk in chunks}
    for chunk in chunks:
        # The start of a chunk can repeat the end of the previous page, so check its last word.
        assert chunk.content.split()[-1].startswith(f"p{chunk.page_end}w")


def test_a_chunk_can_continue_on_the_next_page():
    [chunk] = split_pages(["The end of one page", "and the start of another."])

    assert (chunk.page_start, chunk.page_end) == (1, 2)
