"""Secure PDF upload validation, storage, text extraction, and persistence."""

import hashlib
import uuid
from pathlib import Path
from typing import Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import sanitize_filename, validate_pdf_upload
from app.db.models import DocumentExtraction, UploadedDocument
from app.tools.pdf_extractor import extract_pdf_pages


async def ingest_pdf_upload(
    session: AsyncSession,
    original_filename: str,
    content: bytes,
    content_type: str = "application/pdf",
) -> UploadedDocument:
    settings = get_settings()
    validate_pdf_upload(original_filename, content, settings.max_upload_size_bytes)

    sha256_hash = hashlib.sha256(content).hexdigest()
    safe_name = sanitize_filename(original_filename)
    stored_filename = f"{uuid.uuid4().hex[:12]}_{safe_name}"
    storage_path = settings.upload_path / stored_filename
    storage_path.write_bytes(content)

    try:
        extracted = extract_pdf_pages(content)
        status = "extracted"
        page_count = extracted.page_count
        is_scanned = extracted.is_scanned
        ocr_warning = extracted.ocr_warning
        pages = extracted.pages
    except Exception as exc:
        status = "error"
        page_count = 0
        is_scanned = False
        ocr_warning = f"PDF text extraction failed: {exc}"
        pages = []

    doc = UploadedDocument(
        filename=stored_filename,
        original_filename=original_filename,
        content_type=content_type or "application/pdf",
        file_size_bytes=len(content),
        sha256_hash=sha256_hash,
        storage_path=str(storage_path),
        page_count=page_count,
        extraction_status=status,
        is_scanned=is_scanned,
        ocr_warning=ocr_warning,
        metadata_json={"total_chars": sum(p.char_count for p in pages)},
    )
    session.add(doc)
    await session.flush()

    for page in pages:
        session.add(
            DocumentExtraction(
                document_id=doc.id,
                page_number=page.page_number,
                raw_text=page.raw_text,
                char_count=page.char_count,
                has_ocr_warning=page.has_ocr_warning,
                extracted_tables=[],
            )
        )

    await session.commit()
    await session.refresh(doc)
    return doc


def delete_stored_file(storage_path: str) -> None:
    try:
        p = Path(storage_path)
        if p.exists() and p.is_file():
            p.unlink()
    except OSError:
        pass
