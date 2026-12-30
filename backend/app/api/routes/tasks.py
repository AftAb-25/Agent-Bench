"""Benchmark task management endpoints (predefined + custom tasks)."""

import re
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import BenchmarkTask
from app.db.session import get_db
from app.schemas.tasks import TaskCreate, TaskRead, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return f"{base or 'task'}-{uuid.uuid4().hex[:6]}"


@router.get("", response_model=List[TaskRead])
async def list_tasks(db: AsyncSession = Depends(get_db)):
    tasks = list(
        (
            await db.scalars(
                select(BenchmarkTask).order_by(
                    BenchmarkTask.is_predefined.desc(), BenchmarkTask.created_at
                )
            )
        ).all()
    )
    return tasks


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(task_id: str, db: AsyncSession = Depends(get_db)):
    task = await db.get(BenchmarkTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Benchmark task not found.")
    return task


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(payload: TaskCreate, db: AsyncSession = Depends(get_db)):
    slug = payload.slug.strip() if payload.slug else _slugify(payload.name)
    existing = await db.scalar(select(BenchmarkTask).where(BenchmarkTask.slug == slug))
    if existing:
        raise HTTPException(status_code=409, detail=f"Task slug '{slug}' already exists.")

    task = BenchmarkTask(
        slug=slug,
        name=payload.name,
        category=payload.category,
        description=payload.description,
        prompt_template=payload.prompt_template,
        required_tools=payload.required_tools,
        expected_schema=payload.expected_schema,
        ground_truth=payload.ground_truth,
        grading_weights=payload.grading_weights,
        numeric_tolerance=payload.numeric_tolerance,
        is_predefined=False,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.patch("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: str, payload: TaskUpdate, db: AsyncSession = Depends(get_db)
):
    task = await db.get(BenchmarkTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Benchmark task not found.")

    for field_name, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field_name, value)
    await db.commit()
    await db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: str, db: AsyncSession = Depends(get_db)):
    task = await db.get(BenchmarkTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Benchmark task not found.")
    await db.delete(task)
    await db.commit()
