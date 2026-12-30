"""Benchmark run creation, live SSE monitoring, cancellation, and history routes."""

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import BenchmarkRun, BenchmarkTask, ModelConfig, TaskExecution
from app.db.session import AsyncSessionLocal, get_db
from app.engine.benchmark_runner import benchmark_orchestrator
from app.engine.trajectory_logger import live_event_bus
from app.schemas.benchmarks import (
    BenchmarkRunCreate,
    BenchmarkRunDetail,
    BenchmarkRunRead,
    EvaluationResultRead,
    FailureRecordRead,
    TaskExecutionRead,
)

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


def _serialize_execution(ex: TaskExecution) -> TaskExecutionRead:
    return TaskExecutionRead(
        id=ex.id,
        run_id=ex.run_id,
        task_id=ex.task_id,
        task_name=ex.task.name if ex.task else None,
        model_id=ex.model_id,
        model_name=ex.model.name if ex.model else None,
        provider=ex.model.provider if ex.model else None,
        status=ex.status,
        step_count=ex.step_count,
        tool_call_count=ex.tool_call_count,
        retry_count=ex.retry_count,
        prompt_tokens=ex.prompt_tokens,
        completion_tokens=ex.completion_tokens,
        total_tokens=ex.total_tokens,
        estimated_cost_usd=ex.estimated_cost_usd,
        duration_seconds=ex.duration_seconds,
        final_output_text=ex.final_output_text,
        final_output_json=ex.final_output_json,
        error_message=ex.error_message,
        started_at=ex.started_at,
        completed_at=ex.completed_at,
        created_at=ex.created_at,
        evaluation=EvaluationResultRead.model_validate(ex.evaluation)
        if ex.evaluation
        else None,
        failures=[FailureRecordRead.model_validate(f) for f in (ex.failures or [])],
    )


@router.get("", response_model=List[BenchmarkRunRead])
async def list_benchmark_runs(db: AsyncSession = Depends(get_db)):
    runs = list(
        (
            await db.scalars(
                select(BenchmarkRun).order_by(BenchmarkRun.created_at.desc())
            )
        ).all()
    )
    return runs


@router.post("", response_model=BenchmarkRunDetail, status_code=status.HTTP_201_CREATED)
async def create_benchmark_run(
    payload: BenchmarkRunCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    models = list(
        (
            await db.scalars(
                select(ModelConfig).where(ModelConfig.id.in_(payload.model_ids))
            )
        ).all()
    )
    if len(models) != len(set(payload.model_ids)):
        raise HTTPException(status_code=400, detail="One or more selected models do not exist.")

    tasks = list(
        (
            await db.scalars(
                select(BenchmarkTask).where(BenchmarkTask.id.in_(payload.task_ids))
            )
        ).all()
    )
    if len(tasks) != len(set(payload.task_ids)):
        raise HTTPException(status_code=400, detail="One or more selected tasks do not exist.")

    total_executions = len(models) * len(tasks)
    run = BenchmarkRun(
        name=payload.name,
        description=payload.description,
        status="pending",
        execution_mode=payload.execution_mode,
        selected_model_ids=[m.id for m in models],
        selected_task_ids=[t.id for t in tasks],
        document_ids=payload.document_ids,
        run_config={
            "max_tool_calls": payload.max_tool_calls,
            "execution_timeout_seconds": payload.execution_timeout_seconds,
            "max_retries": payload.max_retries,
        },
        total_executions=total_executions,
    )
    db.add(run)
    await db.flush()

    created_executions: List[TaskExecution] = []
    for task in tasks:
        for model in models:
            ex = TaskExecution(
                run_id=run.id,
                task_id=task.id,
                model_id=model.id,
                status="pending",
            )
            db.add(ex)
            created_executions.append(ex)

    await db.commit()

    session_factory = getattr(request.app.state, "session_factory", AsyncSessionLocal)
    benchmark_orchestrator.start_background_run(run.id, session_factory)

    return await get_benchmark_run(run.id, db)


@router.get("/{run_id}", response_model=BenchmarkRunDetail)
async def get_benchmark_run(run_id: str, db: AsyncSession = Depends(get_db)):
    run = await db.get(BenchmarkRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Benchmark run not found.")

    stmt = (
        select(TaskExecution)
        .where(TaskExecution.run_id == run_id)
        .options(
            selectinload(TaskExecution.model),
            selectinload(TaskExecution.task),
            selectinload(TaskExecution.evaluation),
            selectinload(TaskExecution.failures),
        )
        .order_by(TaskExecution.created_at)
    )
    executions = list((await db.scalars(stmt)).all())

    return BenchmarkRunDetail(
        **BenchmarkRunRead.model_validate(run).model_dump(),
        executions=[_serialize_execution(ex) for ex in executions],
    )


@router.post("/{run_id}/stop")
async def stop_benchmark_run(run_id: str, db: AsyncSession = Depends(get_db)):
    run = await db.get(BenchmarkRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Benchmark run not found.")
    cancelled = benchmark_orchestrator.request_cancel(run_id)
    if not cancelled and run.status in ("pending", "running"):
        run.status = "cancelled"
        await db.commit()
    return {"run_id": run_id, "cancellation_requested": True}


@router.get("/{run_id}/stream")
async def stream_benchmark_run(run_id: str):
    """Server-Sent Events endpoint streaming real-time trajectory and grading updates."""

    async def event_generator():
        async for event in live_event_bus.stream(run_id):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
