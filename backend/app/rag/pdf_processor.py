import io
import re
from typing import Dict, List, Tuple

from fastapi import HTTPException, status
from pypdf import PdfReader

from app.config import settings


def validate_pdf_bytes(filename: str, content: bytes) -> None:
    """Validate uploaded PDF extension, magic header, and size limit."""
    lower_name = (filename or "").lower()
    if not lower_name.endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .pdf files are supported for knowledge ingestion.",
        )
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"PDF exceeds maximum allowed size of {settings.max_upload_mb} MB.",
        )
    if not content.lstrip().startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file signature.",
        )


def extract_pdf_pages(content: bytes) -> List[Tuple[int, str]]:
    """Extract cleaned text page-by-page from a PDF byte buffer."""
    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse PDF document: {exc}",
        ) from exc

    pages: List[Tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        cleaned = re.sub(r"\s+", " ", raw).strip()
        if cleaned:
            pages.append((idx, cleaned))
    if not pages:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No readable text found in PDF (scanned image-only PDFs are not supported).",
        )
    return pages


def chunk_pages(
    pages: List[Tuple[int, str]], chunk_size: int = 500, overlap: int = 80
) -> List[Dict[str, object]]:
    """Split page text into overlapping chunks preserving page numbers."""
    chunks: List[Dict[str, object]] = []
    step = max(chunk_size - overlap, 100)
    for page_num, text in pages:
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if end < len(text):
                last_space = text.rfind(" ", start, end)
                if last_space > start + 150:
                    end = last_space
            snippet = text[start:end].strip()
            if snippet:
                chunks.append({"page": page_num, "content": snippet})
            if end >= len(text):
                break
            start = max(end - overlap, start + step)
    return chunks
