import pytest

from backend.services.file_parser import parse_file_async


async def test_text_file_is_read_as_utf8_without_null_characters(tmp_path):
    path = tmp_path / "note.md"
    path.write_text("Xin chào\x00 bạn", encoding="utf-8")

    assert await parse_file_async(path) == "Xin chào bạn"


async def test_unsupported_extension_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Unsupported file type"):
        await parse_file_async(tmp_path / "image.png")
