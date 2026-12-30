"""PDF extraction utility and agent tool with page preservation and scanned-PDF detection."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from pypdf import PdfReader

from app.tools.base import BaseTool, ToolContext, ToolResult

SCANNED_PAGE_CHAR_THRESHOLD = 25


@dataclass
class ExtractedPage:
    page_number: int
    raw_text: str
    char_count: int
    has_ocr_warning: bool


@dataclass
class PDFExtractionOutput:
    page_count: int
    pages: List[ExtractedPage]
    is_scanned: bool
    ocr_warning: Optional[str]


def extract_pdf_pages(source: Union[str, Path, bytes]) -> PDFExtractionOutput:
    """Extract text page-by-page from a PDF file path or raw bytes."""
    stream = BytesIO(source) if isinstance(source, (bytes, bytearray)) else str(source)
    reader = PdfReader(stream)
    pages: List[ExtractedPage] = []
    low_text_pages: List[int] = []

    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        char_count = len(text)
        has_warning = char_count < SCANNED_PAGE_CHAR_THRESHOLD
        if has_warning:
            low_text_pages.append(idx)
        pages.append(
            ExtractedPage(
                page_number=idx,
                raw_text=text,
                char_count=char_count,
                has_ocr_warning=has_warning,
            )
        )

    page_count = len(pages)
    is_scanned = page_count > 0 and len(low_text_pages) == page_count
    ocr_warning: Optional[str] = None
    if low_text_pages:
        ocr_warning = (
            f"Pages {low_text_pages} contain little or no selectable text and may be scanned images. "
            "Configure an OCR backend (e.g., Tesseract) for full scanned-PDF text recovery."
        )

    return PDFExtractionOutput(
        page_count=page_count,
        pages=pages,
        is_scanned=is_scanned,
        ocr_warning=ocr_warning,
    )


class PDFExtractorTool(BaseTool):
    name = "pdf_extractor"
    description = (
        "Read extracted page-by-page text from one or all uploaded PDF documents in this benchmark run. "
        "Preserves page numbers and reports OCR warnings for scanned pages."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "document_id": {
                "type": "string",
                "description": "Optional specific document ID or filename. Omit to inspect all documents.",
            },
            "page_numbers": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "Optional list of 1-based page numbers to retrieve.",
            },
        },
        "required": [],
    }

    async def execute(self, arguments: Dict[str, Any], context: ToolContext) -> ToolResult:
        if not context.documents:
            return ToolResult(
                success=False,
                error="No PDF documents are attached to this benchmark execution.",
            )

        requested_doc = arguments.get("document_id")
        requested_pages = arguments.get("page_numbers")
        page_filter = set(int(p) for p in requested_pages) if isinstance(requested_pages, list) else None

        matched_docs: List[Dict[str, Any]] = []
        for doc_id, pages in context.documents.items():
            meta = context.document_meta.get(doc_id, {})
            fname = meta.get("original_filename", meta.get("filename", doc_id))
            if requested_doc and requested_doc not in (doc_id, fname):
                continue

            filtered = [
                {
                    "page_number": p.page_number,
                    "text": p.text,
                    "has_ocr_warning": p.has_ocr_warning,
                }
                for p in pages
                if page_filter is None or p.page_number in page_filter
            ]
            matched_docs.append(
                {
                    "document_id": doc_id,
                    "filename": fname,
                    "page_count": len(pages),
                    "is_scanned": meta.get("is_scanned", False),
                    "ocr_warning": meta.get("ocr_warning"),
                    "pages": filtered,
                }
            )

        if not matched_docs:
            return ToolResult(
                success=False,
                error=f"Document '{requested_doc}' was not found in the attached benchmark dataset.",
            )

        return ToolResult(
            success=True,
            data={"document_count": len(matched_docs), "documents": matched_docs},
        )
