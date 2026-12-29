from pathlib import Path

import pytest

from backend.services.chunker import normalize_text_for_chunking, split_text

FIXTURE = Path(__file__).parents[1] / "fixtures" / "efficientnet_extract.txt"


@pytest.mark.parametrize("text", ["", "   ", "\n\n"])
def test_blank_text_produces_no_chunks(text):
    assert split_text(text) == []


def test_word_hyphenated_across_lines_is_rejoined():
    assert normalize_text_for_chunking("we sys-\ntematically study") == "we systematically study"


def test_blank_line_keeps_paragraphs_separate():
    assert normalize_text_for_chunking("first part\n\nsecond part") == "first part\n\nsecond part"


def test_null_characters_are_removed():
    assert "\x00" not in normalize_text_for_chunking("abc\x00def")


def test_real_pdf_text_is_split_without_losing_the_start_or_end():
    chunks = split_text(FIXTURE.read_text(encoding="utf-8"))

    assert len(chunks) > 10
    assert all(chunk.strip() for chunk in chunks)
    assert "Rethinking Model Scaling" in chunks[0]
    assert "log-scale" in chunks[-1]
