"""Benchmark report generation and download routes (CSV, JSON, PDF)."""

from pathlib import Path
from typing import List, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BenchmarkReport
from app.db.session import get_db
from app.schemas.benchmarks import BenchmarkReportRead
from app.services.report_service import generate_benchmark_report

router = APIRouter(prefix="/reports", tags=["reports"])

MEDIA_TYPES = {
    "csv": "text/csv",
    "json": "application/json",
    "pdf": "application/pdf",
}


@router.get("", response_model=List[BenchmarkReportRead])
async def list_reports(db: AsyncSession = Depends(get_db)):
    reports = list(
        (
            await db.scalars(
                select(BenchmarkReport).order_by(BenchmarkReport.created_at.desc())
            )
        ).all()
    )
    return reports


@router.post(
    "/runs/{run_id}/generate",
    response_model=BenchmarkReportRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_run_report(
    run_id: str,
    report_format: Literal["csv", "json", "pdf"] = Query(default="pdf"),
    db: AsyncSession = Depends(get_db),
):
    try:
        report = await generate_benchmark_report(db, run_id, report_format)
        return report
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{report_id}/download")
async def download_report(report_id: str, db: AsyncSession = Depends(get_db)):
    report = await db.get(BenchmarkReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(report.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file is missing on disk.")
    return FileResponse(
        path=str(path),
        filename=report.filename,
        media_type=MEDIA_TYPES.get(report.report_format, "application/octet-stream"),
    )
