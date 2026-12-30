"""Export service generating CSV, JSON, and ReportLab PDF benchmark reports."""

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.db.models import BenchmarkReport, BenchmarkRun, TaskExecution


async def _collect_run_rows(
    session: AsyncSession, run_id: str
) -> tuple[BenchmarkRun, List[Dict[str, Any]]]:
    run = await session.get(BenchmarkRun, run_id)
    if not run:
        raise ValueError(f"Benchmark run '{run_id}' not found.")

    stmt = (
        select(TaskExecution)
        .where(TaskExecution.run_id == run_id)
        .options(
            selectinload(TaskExecution.model),
            selectinload(TaskExecution.task),
            selectinload(TaskExecution.evaluation),
            selectinload(TaskExecution.failures),
        )
    )
    executions = list((await session.scalars(stmt)).all())
    rows: List[Dict[str, Any]] = []
    for ex in executions:
        ev = ex.evaluation
        rows.append(
            {
                "execution_id": ex.id,
                "model_name": ex.model.name if ex.model else ex.model_id,
                "provider": ex.model.provider if ex.model else "",
                "task_name": ex.task.name if ex.task else ex.task_id,
                "status": ex.status,
                "overall_score": ev.overall_score if ev else 0.0,
                "accuracy_score": ev.accuracy_score if ev else 0.0,
                "calculation_score": ev.calculation_score if ev else 0.0,
                "tool_use_score": ev.tool_use_score if ev else 0.0,
                "citation_score": ev.citation_score if ev else 0.0,
                "completeness_score": ev.completeness_score if ev else 0.0,
                "format_compliance_score": ev.format_compliance_score if ev else 0.0,
                "reliability_score": ev.reliability_score if ev else 0.0,
                "efficiency_score": ev.efficiency_score if ev else 0.0,
                "passed": ev.passed if ev else False,
                "duration_seconds": ex.duration_seconds,
                "total_tokens": ex.total_tokens,
                "estimated_cost_usd": ex.estimated_cost_usd,
                "tool_call_count": ex.tool_call_count,
                "retry_count": ex.retry_count,
                "failure_categories": [f.category for f in ex.failures],
            }
        )
    return run, rows


def _summarize_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {
            "total_executions": 0,
            "avg_score": 0.0,
            "total_tokens": 0,
            "total_cost_usd": 0.0,
            "pass_rate": 0.0,
        }
    avg_score = round(sum(r["overall_score"] for r in rows) / len(rows), 2)
    total_tokens = sum(r["total_tokens"] for r in rows)
    total_cost = round(sum(r["estimated_cost_usd"] for r in rows), 6)
    pass_rate = round(100.0 * sum(1 for r in rows if r["passed"]) / len(rows), 2)
    return {
        "total_executions": len(rows),
        "avg_score": avg_score,
        "total_tokens": total_tokens,
        "total_cost_usd": total_cost,
        "pass_rate": pass_rate,
    }


def _generate_pdf_bytes(run: BenchmarkRun, rows: List[Dict[str, Any]], summary: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=f"AgentBench Report - {run.name}")
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"AgentBench Evaluation Report: {run.name}", styles["Title"]),
        Spacer(1, 8),
        Paragraph(
            f"Run ID: {run.id} | Status: {run.status} | Mode: {run.execution_mode} | "
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Normal"],
        ),
        Spacer(1, 12),
        Paragraph("Executive Summary", styles["Heading2"]),
        Paragraph(
            f"Total Executions: {summary['total_executions']} | "
            f"Average Score: {summary['avg_score']}/100 | "
            f"Pass Rate: {summary['pass_rate']}% | "
            f"Total Tokens: {summary['total_tokens']:,} | "
            f"Total Cost: ${summary['total_cost_usd']:.4f}",
            styles["Normal"],
        ),
        Spacer(1, 14),
        Paragraph("Execution Results", styles["Heading2"]),
    ]

    table_data = [
        ["Model", "Task", "Status", "Score", "Tokens", "Cost ($)", "Time (s)"]
    ]
    for r in rows:
        table_data.append(
            [
                r["model_name"][:22],
                r["task_name"][:28],
                r["status"],
                f"{r['overall_score']:.1f}",
                f"{r['total_tokens']:,}",
                f"{r['estimated_cost_usd']:.4f}",
                f"{r['duration_seconds']:.2f}",
            ]
        )

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18181b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d4d4d8")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f4f5")]),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()


async def generate_benchmark_report(
    session: AsyncSession, run_id: str, report_format: str
) -> BenchmarkReport:
    fmt = report_format.lower()
    if fmt not in ("csv", "json", "pdf"):
        raise ValueError("Unsupported report format. Use 'csv', 'json', or 'pdf'.")

    run, rows = await _collect_run_rows(session, run_id)
    summary = _summarize_rows(rows)
    settings = get_settings()
    filename = f"agentbench_{run_id[:8]}_{uuid.uuid4().hex[:6]}.{fmt}"
    target_path: Path = settings.report_path / filename

    if fmt == "json":
        payload = {
            "run": {
                "id": run.id,
                "name": run.name,
                "status": run.status,
                "execution_mode": run.execution_mode,
                "created_at": run.created_at.isoformat() if run.created_at else None,
            },
            "summary": summary,
            "executions": rows,
        }
        content_bytes = json.dumps(payload, indent=2).encode("utf-8")
    elif fmt == "csv":
        output = io.StringIO()
        fieldnames = (
            list(rows[0].keys())
            if rows
            else ["execution_id", "model_name", "task_name", "status", "overall_score"]
        )
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            flat = dict(r)
            flat["failure_categories"] = "; ".join(flat.get("failure_categories", []))
            writer.writerow(flat)
        content_bytes = output.getvalue().encode("utf-8")
    else:
        content_bytes = _generate_pdf_bytes(run, rows, summary)

    target_path.write_bytes(content_bytes)

    report = BenchmarkReport(
        run_id=run_id,
        report_format=fmt,
        filename=filename,
        storage_path=str(target_path),
        file_size_bytes=len(content_bytes),
        summary_metrics=summary,
    )
    session.add(report)
    await session.commit()
    await session.refresh(report)
    return report
