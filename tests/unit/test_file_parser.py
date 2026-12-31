from io import BytesIO

import pytest
from pypdf import PdfReader, PdfWriter

from backend.ai.rag import parsing
from backend.ai.rag.parsing import UnreadableFile, parse_file
from backend.core.config import get_settings


async def test_text_file_is_read_as_utf8_without_null_characters(tmp_path):
    path = tmp_path / "note.md"
    path.write_text("Xin chào\x00 bạn", encoding="utf-8")

    assert await parse_file(path, "md") == ["Xin chào bạn"]


def pdf(*texts):
    """Build a PDF with one line of text per page."""
    objects = ["<</Type/Catalog/Pages 2 0 R>>", None, "<</Type/Font/Subtype/Type1/BaseFont/Arial>>"]
    pages = []
    for text in texts:
        stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
        objects.append(f"<</Length {len(stream)}>>stream\n{stream}\nendstream")
        objects.append(
            f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents {len(objects)} 0 R"
            "/Resources<</Font<</F1 3 0 R>>>>>>"
        )
        pages.append(f"{len(objects)} 0 R")
    objects[1] = f"<</Type/Pages/Count {len(pages)}/Kids[{' '.join(pages)}]>>"
    body, offsets = "%PDF-1.4\n", []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(body))
        body += f"{number} 0 obj{content}endobj\n"
    table = "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    size = len(objects) + 1
    xref = f"xref\n0 {size}\n0000000000 65535 f \n{table}trailer<</Size {size}/Root 1 0 R>>\n"
    return f"{body}{xref}startxref\n{len(body)}\n%%EOF".encode()


async def test_pdf_text_is_returned_per_page(tmp_path):
    path = tmp_path / "original"
    path.write_bytes(pdf("First page", "", "Third page"))

    assert await parse_file(path, "pdf") == ["First page", "", "Third page"]


async def test_a_restricted_pdf_that_opens_without_a_password_is_read(tmp_path):
    writer = PdfWriter(clone_from=PdfReader(BytesIO(pdf("Do not print"))))
    writer.encrypt(user_password="", owner_password="owner", algorithm="AES-256")
    path = tmp_path / "original"
    writer.write(path)

    assert await parse_file(path, "pdf") == ["Do not print"]


@pytest.mark.parametrize("parser_url", ["", "https://parser.example"])
async def test_a_pdf_with_too_many_pages_is_rejected_unread(tmp_path, monkeypatch, parser_url):
    monkeypatch.setattr(get_settings(), "max_pdf_pages", 2)
    monkeypatch.setattr(get_settings(), "pdf_parse_api_url", parser_url)
    path = tmp_path / "original"
    path.write_bytes(pdf("One", "Two"))
    assert await parse_file(path, "pdf") == ["One", "Two"]

    monkeypatch.setattr("pypdf.PageObject.extract_text", lambda _page: pytest.fail("Page was read"))
    path.write_bytes(pdf("One", "Two", "Three"))
    with pytest.raises(UnreadableFile, match="too_long"):
        await parse_file(path, "pdf")


async def test_broken_characters_are_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(parsing, "_read_pdf_pages", lambda _path: ["Good \ud835text"])

    assert await parse_file(tmp_path, "pdf") == ["Good text"]


async def test_a_file_that_only_claims_to_be_a_pdf_is_rejected(tmp_path):
    path = tmp_path / "original"
    path.write_bytes(b"MZ")

    with pytest.raises(UnreadableFile, match="unreadable"):
        await parse_file(path, "pdf")
