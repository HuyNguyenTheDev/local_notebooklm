"""
services/file_parser.py — Parse file thanh raw text.

Chien luoc:
    1. PDF: uu tien pypdf local.
    2. PDF: fallback goi OCR API neu pypdf fail/empty.
    3. txt / md -> doc thang.
"""

import asyncio
from pathlib import Path

import httpx
from pypdf import PdfReader

from backend.config import PDF_PARSE_API_URL

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


async def parse_file_async(file_path: Path) -> str:
    """Parse file -> raw text string (async)."""
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {suffix}")

    if suffix == ".pdf":
        return await _parse_pdf_async(file_path)

    # Đọc txt/md và lọc bỏ null character (\u0000) để tránh lỗi PostgreSQL
    text = await asyncio.to_thread(file_path.read_text, encoding="utf-8", errors="replace")
    return text.replace("\x00", "")


async def _parse_pdf_async(file_path: Path) -> str:
    # 1) Uu tien pypdf local
    try:
        local_text = await asyncio.to_thread(_parse_pdf_local, file_path)
        if local_text.strip():
            return local_text
    except Exception as exc:
        print(f"[WARN] pypdf failed ({exc}), fallback to OCR API")

    # 2) Fallback OCR API neu co
    if PDF_PARSE_API_URL:
        try:
            return await _call_pdf_api(file_path)
        except Exception as exc:
            print(f"[WARN] PDF OCR API failed ({exc})")

    return ""


async def _call_pdf_api(file_path: Path) -> str:
    content = await asyncio.to_thread(file_path.read_bytes)
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            PDF_PARSE_API_URL,
            files={"file": (file_path.name, content, "application/pdf")},
        )
        response.raise_for_status()
        data = response.json()
        return data.get("text") or data.get("content") or ""


def _parse_pdf_local(file_path: Path) -> str:
    reader = PdfReader(str(file_path))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    return "\n".join(page for page in pages if page)
