"""Trajectory explorer routes returning ordered events and tool calls per execution."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.routes.benchmarks import _serialize_execution
from app.db.models import ExecutionEvent, TaskExecution, ToolCallRecord
from app.db.session import get_db
from app.schemas.benchmarks import (
    ExecutionEventRead,
    TaskExecutionRead,
    ToolCallRead,
    TrajectoryRead,
)

router = APIRouter(prefix="/trajectories", tags=["trajectories"])


@router.get("", response_model=List[TaskExecutionRead])
async def list_executions(
    run_id: Optional[str] = Query(default=None),
    model_id: Optional[str] = Query(default=None),
    task_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(TaskExecution)
        .options(
            selectinload(TaskExecution.model),
            selectinload(TaskExecution.task),
            selectinload(TaskExecution.evaluation),
            selectinload(TaskExecution.failures),
        )
        .order_by(TaskExecution.created_at.desc())
        .limit(limit)
    )
    if run_id:
        stmt = stmt.where(TaskExecution.run_id == run_id)
    if model_id:
        stmt = stmt.where(TaskExecution.model_id == model_id)
    if task_id:
        stmt = stmt.where(TaskExecution.task_id == task_id)

    executions = list((await db.scalars(stmt)).all())
    return [_serialize_execution(ex) for ex in executions]


@router.get("/{execution_id}", response_model=TrajectoryRead)
async def get_execution_trajectory(
    execution_id: str, db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(TaskExecution)
        .where(TaskExecution.id == execution_id)
        .options(
            selectinload(TaskExecution.model),
            selectinload(TaskExecution.task),
            selectinload(TaskExecution.evaluation),
            selectinload(TaskExecution.failures),
        )
    )
    execution = await db.scalar(stmt)
    if not execution:
        raise HTTPException(status_code=404, detail="Task execution not found.")

    events = list(
        (
            await db.scalars(
                select(ExecutionEvent)
                .where(ExecutionEvent.execution_id == execution_id)
                .order_by(ExecutionEvent.sequence_number)
            )
        ).all()
    )
    tool_calls = list(
        (
            await db.scalars(
                select(ToolCallRecord)
                .where(ToolCallRecord.execution_id == execution_id)
                .order_by(ToolCallRecord.created_at)
            )
        ).all()
    )

    return TrajectoryRead(
        execution=_serialize_execution(execution),
        events=[ExecutionEventRead.model_validate(e) for e in events],
        tool_calls=[ToolCallRead.model_validate(tc) for tc in tool_calls],
    )
