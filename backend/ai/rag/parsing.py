"""Extract text from uploaded files, one string per page."""

import asyncio
import logging
from pathlib import Path

import httpx
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

# Longer texts would need too much memory and time for their embeddings. This also covers text
# files, which have no pages.
MAX_TEXT_LENGTH = 5_000_000

CONTENT_TYPES = {"pdf": "application/pdf", "txt": "text/plain", "md": "text/markdown"}


class UnreadableFile(Exception):
    """The file itself is the problem, so trying again cannot help."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


async def parse_file(path: Path, file_type: str) -> list[str]:
    """Return the text of each page. Text files count as one page."""
    if file_type == "pdf":
        pages = await _parse_pdf(path)
    else:
        pages = [await asyncio.to_thread(path.read_text, encoding="utf-8", errors="replace")]
    pages = [_clean(page) for page in pages]
    if not any(pages):
        raise UnreadableFile("no_text")
    if sum(map(len, pages)) > MAX_TEXT_LENGTH:
        raise UnreadableFile("too_long")
    return pages


def _clean(page: str) -> str:
    """Remove what Postgres cannot store: null characters and halves of broken characters."""
    return page.replace("\x00", "").encode("utf-8", errors="ignore").decode("utf-8").strip()


async def _parse_pdf(path: Path) -> list[str]:
    try:
        pages = await asyncio.to_thread(_read_pdf_pages, path)
    except UnreadableFile as exc:
        if exc.code == "too_long" or not get_settings().pdf_parse_api_url:
            raise
        logger.warning("pypdf failed, trying the PDF API", exc_info=True)
        pages = []
    # A scanned PDF has pages but no text. The external API may support OCR.
    if not any(page.strip() for page in pages) and get_settings().pdf_parse_api_url:
        pages = [await _call_pdf_api(path)]
    return pages


def _read_pdf_pages(path: Path) -> list[str]:
    with path.open("rb") as file:
        # The file name is chosen by the user, so check what the file really is.
        if b"%PDF-" not in file.read(1024):
            raise UnreadableFile("unreadable")
    try:
        pages = PdfReader(path).pages
        # Counting is quick, reading is slow, so refuse long files before reading them.
        if len(pages) > get_settings().max_pdf_pages:
            raise UnreadableFile("too_long")
        return [page.extract_text() or "" for page in pages]
    except UnreadableFile:
        raise
    except FileNotDecryptedError as exc:
        raise UnreadableFile("encrypted") from exc
    except Exception as exc:  # Broken PDFs make pypdf fail in many different ways
        raise UnreadableFile("unreadable") from exc


async def _call_pdf_api(path: Path) -> str:
    content = await asyncio.to_thread(path.read_bytes)
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            get_settings().pdf_parse_api_url,
            files={"file": (path.name, content, "application/pdf")},
        )
    response.raise_for_status()
    data = response.json()
    return data.get("text") or data.get("content") or ""
