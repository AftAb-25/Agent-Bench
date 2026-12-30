"""PDF document upload, extraction inspection, and sample dataset ingestion routes."""

from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DocumentExtraction, UploadedDocument
from app.db.session import get_db
from app.schemas.tasks import DocumentPageRead, DocumentRead
from app.services.document_service import delete_stored_file, ingest_pdf_upload
from app.services.sample_data import generate_sample_financial_pdfs

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=List[DocumentRead])
async def list_documents(db: AsyncSession = Depends(get_db)):
    docs = list(
        (
            await db.scalars(
                select(UploadedDocument).order_by(UploadedDocument.created_at.desc())
            )
        ).all()
    )
    return docs


@router.post("/upload", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    try:
        doc = await ingest_pdf_upload(
            session=db,
            original_filename=file.filename or "document.pdf",
            content=content,
            content_type=file.content_type or "application/pdf",
        )
        return doc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/load-samples", response_model=List[DocumentRead], status_code=status.HTTP_201_CREATED)
async def load_sample_documents(db: AsyncSession = Depends(get_db)):
    """Generate and ingest realistic FY2023 & FY2024 financial PDFs for immediate benchmarking."""
    ingested: List[UploadedDocument] = []
    for filename, pdf_bytes in generate_sample_financial_pdfs():
        doc = await ingest_pdf_upload(db, filename, pdf_bytes)
        ingested.append(doc)
    return ingested


@router.get("/{document_id}/pages", response_model=List[DocumentPageRead])
async def get_document_pages(document_id: str, db: AsyncSession = Depends(get_db)):
    doc = await db.get(UploadedDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    pages = list(
        (
            await db.scalars(
                select(DocumentExtraction)
                .where(DocumentExtraction.document_id == document_id)
                .order_by(DocumentExtraction.page_number)
            )
        ).all()
    )
    return [
        DocumentPageRead(
            id=p.id,
            page_number=p.page_number,
            char_count=p.char_count,
            has_ocr_warning=p.has_ocr_warning,
            preview=p.raw_text[:500],
        )
        for p in pages
    ]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db)):
    doc = await db.get(UploadedDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    storage_path = doc.storage_path
    await db.delete(doc)
    await db.commit()
    delete_stored_file(storage_path)
