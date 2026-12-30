"""Analytics routes: Overview dashboard, Model Comparison, and Failure Mode Analysis."""

from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    BenchmarkRun,
    BenchmarkTask,
    FailureRecord,
    ModelConfig,
    TaskExecution,
    UploadedDocument,
)
from app.db.session import get_db
from app.evaluation.failure_analyzer import build_failure_report_summary

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _apply_execution_filters(
    stmt,
    model_id: Optional[str],
    task_id: Optional[str],
    run_id: Optional[str],
    date_from: Optional[datetime],
    date_to: Optional[datetime],
):
    if model_id:
        stmt = stmt.where(TaskExecution.model_id == model_id)
    if task_id:
        stmt = stmt.where(TaskExecution.task_id == task_id)
    if run_id:
        stmt = stmt.where(TaskExecution.run_id == run_id)
    if date_from:
        stmt = stmt.where(TaskExecution.created_at >= date_from)
    if date_to:
        stmt = stmt.where(TaskExecution.created_at <= date_to)
    return stmt


@router.get("/overview")
async def get_overview_metrics(db: AsyncSession = Depends(get_db)):
    models = list((await db.scalars(select(ModelConfig))).all())
    tasks = list((await db.scalars(select(BenchmarkTask))).all())
    runs = list(
        (
            await db.scalars(
                select(BenchmarkRun).order_by(BenchmarkRun.created_at.desc())
            )
        ).all()
    )
    docs = list((await db.scalars(select(UploadedDocument))).all())
    executions = list(
        (
            await db.scalars(
                select(TaskExecution).options(
                    selectinload(TaskExecution.model),
                    selectinload(TaskExecution.evaluation),
                )
            )
        ).all()
    )

    completed = [e for e in executions if e.status == "completed"]
    scored = [e for e in executions if e.evaluation is not None]
    avg_score = (
        round(sum(e.evaluation.overall_score for e in scored) / len(scored), 2)
        if scored
        else None
    )
    total_tokens = sum(e.total_tokens for e in executions)
    total_cost = round(sum(e.estimated_cost_usd for e in executions), 6)

    # Best performing model from actual evaluation scores
    scores_by_model: Dict[str, List[float]] = defaultdict(list)
    names_by_model: Dict[str, str] = {}
    for ex in scored:
        scores_by_model[ex.model_id].append(ex.evaluation.overall_score)
        names_by_model[ex.model_id] = ex.model.name if ex.model else ex.model_id

    best_model = None
    if scores_by_model:
        ranked = sorted(
            (
                (mid, round(sum(vals) / len(vals), 2), len(vals))
                for mid, vals in scores_by_model.items()
            ),
            key=lambda x: x[1],
            reverse=True,
        )
        top_id, top_score, top_count = ranked[0]
        best_model = {
            "model_id": top_id,
            "model_name": names_by_model[top_id],
            "average_score": top_score,
            "executions": top_count,
        }

    return {
        "counts": {
            "models": len(models),
            "configured_models": sum(1 for m in models if m.is_configured),
            "tasks": len(tasks),
            "documents": len(docs),
            "runs": len(runs),
            "active_runs": sum(1 for r in runs if r.status in ("pending", "running")),
            "executions": len(executions),
            "completed_executions": len(completed),
        },
        "metrics": {
            "average_score": avg_score,
            "total_tokens": total_tokens,
            "total_cost_usd": total_cost,
            "success_rate": round(100.0 * len(completed) / len(executions), 1)
            if executions
            else None,
        },
        "best_performing_model": best_model,
        "recent_runs": [
            {
                "id": r.id,
                "name": r.name,
                "status": r.status,
                "execution_mode": r.execution_mode,
                "total_executions": r.total_executions,
                "completed_executions": r.completed_executions,
                "failed_executions": r.failed_executions,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in runs[:5]
        ],
    }


@router.get("/comparison")
async def get_model_comparison(
    model_id: Optional[str] = Query(default=None),
    task_id: Optional[str] = Query(default=None),
    run_id: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(TaskExecution).options(
        selectinload(TaskExecution.model),
        selectinload(TaskExecution.task),
        selectinload(TaskExecution.evaluation),
    )
    stmt = _apply_execution_filters(stmt, model_id, task_id, run_id, date_from, date_to)
    executions = list((await db.scalars(stmt)).all())

    by_model: Dict[str, List[TaskExecution]] = defaultdict(list)
    heatmap_bucket: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))
    task_names: Dict[str, str] = {}
    model_names: Dict[str, str] = {}

    for ex in executions:
        by_model[ex.model_id].append(ex)
        m_name = ex.model.name if ex.model else ex.model_id
        t_name = ex.task.name if ex.task else ex.task_id
        model_names[ex.model_id] = m_name
        task_names[ex.task_id] = t_name
        if ex.evaluation:
            heatmap_bucket[ex.task_id][ex.model_id].append(ex.evaluation.overall_score)

    model_summaries: List[Dict[str, Any]] = []
    for mid, execs in by_model.items():
        total = len(execs)
        scored = [e.evaluation for e in execs if e.evaluation is not None]
        failed = sum(1 for e in execs if e.status != "completed")
        sample_model = execs[0].model
        avg = lambda vals: round(sum(vals) / len(vals), 2) if vals else 0.0

        model_summaries.append(
            {
                "model_id": mid,
                "model_name": sample_model.name if sample_model else mid,
                "provider": sample_model.provider if sample_model else "unknown",
                "executions": total,
                "overall_score": avg([ev.overall_score for ev in scored]),
                "accuracy_score": avg([ev.accuracy_score for ev in scored]),
                "calculation_score": avg([ev.calculation_score for ev in scored]),
                "tool_use_score": avg([ev.tool_use_score for ev in scored]),
                "citation_accuracy": avg([ev.citation_score for ev in scored]),
                "completeness_score": avg([ev.completeness_score for ev in scored]),
                "format_compliance_score": avg([ev.format_compliance_score for ev in scored]),
                "avg_execution_time": avg([e.duration_seconds for e in execs]),
                "total_tokens": sum(e.total_tokens for e in execs),
                "estimated_cost_usd": round(sum(e.estimated_cost_usd for e in execs), 6),
                "total_tool_calls": sum(e.tool_call_count for e in execs),
                "total_retries": sum(e.retry_count for e in execs),
                "failure_rate": round((failed / total) * 100.0, 2) if total else 0.0,
            }
        )

    model_summaries.sort(key=lambda x: x["overall_score"], reverse=True)
    best_model = model_summaries[0] if model_summaries else None

    heatmap = []
    for tid, per_model in heatmap_bucket.items():
        row: Dict[str, Any] = {"task_id": tid, "task_name": task_names[tid], "scores": {}}
        for mid, vals in per_model.items():
            row["scores"][model_names[mid]] = round(sum(vals) / len(vals), 2)
        heatmap.append(row)

    return {
        "total_executions": len(executions),
        "best_model": best_model,
        "models": model_summaries,
        "task_heatmap": heatmap,
    }


@router.get("/failures")
async def get_failure_analysis(
    model_id: Optional[str] = Query(default=None),
    task_id: Optional[str] = Query(default=None),
    run_id: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    exec_stmt = _apply_execution_filters(
        select(TaskExecution), model_id, task_id, run_id, date_from, date_to
    )
    executions = list((await db.scalars(exec_stmt)).all())
    exec_ids = [e.id for e in executions]

    if exec_ids:
        fail_stmt = select(FailureRecord).where(FailureRecord.execution_id.in_(exec_ids))
        failure_records = list((await db.scalars(fail_stmt)).all())
    else:
        failure_records = []

    successful = sum(1 for e in executions if e.status == "completed")
    failed = len(executions) - successful
    return build_failure_report_summary(
        total_executions=len(executions),
        successful_executions=successful,
        failed_executions=failed,
        records=failure_records,
    )
