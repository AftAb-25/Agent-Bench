"""Benchmark Run Orchestrator supporting sequential/concurrent execution, cancellation, and grading."""

import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.adapters.factory import create_adapter_for_model
from app.core.config import get_settings
from app.db.models import (
    BenchmarkRun,
    BenchmarkTask,
    DocumentExtraction,
    EvaluationResult,
    FailureRecord,
    ModelConfig,
    TaskExecution,
    ToolCallRecord,
    UploadedDocument,
)
from app.engine.agent_runner import AgentExecutionConfig, AgentExecutionEngine
from app.engine.trajectory_logger import live_event_bus
from app.evaluation.failure_analyzer import FailureAnalyzer
from app.evaluation.grader import GradingEngine
from app.tools.base import DocumentPageData, ToolContext
from app.tools.registry import ToolRegistry


class BenchmarkOrchestrator:
    """Manages active benchmark runs, background tasks, and safe cooperative cancellation."""

    def __init__(self) -> None:
        self._cancel_events: Dict[str, asyncio.Event] = {}
        self._background_tasks: Dict[str, asyncio.Task[None]] = {}
        self.grader = GradingEngine()
        self.failure_analyzer = FailureAnalyzer()

    def is_running(self, run_id: str) -> bool:
        task = self._background_tasks.get(run_id)
        return task is not None and not task.done()

    def request_cancel(self, run_id: str) -> bool:
        event = self._cancel_events.get(run_id)
        if event:
            event.set()
            return True
        return False

    def start_background_run(
        self, run_id: str, session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        cancel_event = asyncio.Event()
        self._cancel_events[run_id] = cancel_event
        bg_task = asyncio.create_task(
            self.execute_run(run_id, session_factory, cancel_event)
        )
        self._background_tasks[run_id] = bg_task

    async def _build_tool_context(
        self,
        session: AsyncSession,
        document_ids: List[str],
        task: BenchmarkTask,
    ) -> ToolContext:
        ctx = ToolContext(expected_schema=task.expected_schema or {})
        if not document_ids:
            return ctx

        docs = (
            await session.scalars(
                select(UploadedDocument).where(UploadedDocument.id.in_(document_ids))
            )
        ).all()
        for doc in docs:
            pages = (
                await session.scalars(
                    select(DocumentExtraction)
                    .where(DocumentExtraction.document_id == doc.id)
                    .order_by(DocumentExtraction.page_number)
                )
            ).all()
            ctx.document_meta[doc.id] = {
                "filename": doc.filename,
                "original_filename": doc.original_filename,
                "page_count": doc.page_count,
                "is_scanned": doc.is_scanned,
                "ocr_warning": doc.ocr_warning,
            }
            ctx.documents[doc.id] = [
                DocumentPageData(
                    document_id=doc.id,
                    filename=doc.original_filename,
                    page_number=p.page_number,
                    text=p.raw_text,
                    has_ocr_warning=p.has_ocr_warning,
                )
                for p in pages
            ]
        return ctx

    async def _run_single_execution(
        self,
        execution_id: str,
        session_factory: async_sessionmaker[AsyncSession],
        cancel_event: asyncio.Event,
        semaphore: Optional[asyncio.Semaphore] = None,
    ) -> str:
        async def _inner() -> str:
            async with session_factory() as session:
                execution = await session.get(TaskExecution, execution_id)
                if not execution:
                    return "failed"
                run = await session.get(BenchmarkRun, execution.run_id)
                task = await session.get(BenchmarkTask, execution.task_id)
                model = await session.get(ModelConfig, execution.model_id)
                if not run or not task or not model:
                    execution.status = "failed"
                    execution.error_message = "Missing run, task, or model reference."
                    await session.commit()
                    return "failed"

                tool_context = await self._build_tool_context(
                    session, run.document_ids or [], task
                )
                run_cfg = run.run_config or {}
                engine_cfg = AgentExecutionConfig(
                    max_tool_calls=int(run_cfg.get("max_tool_calls", 12)),
                    execution_timeout_seconds=int(
                        run_cfg.get("execution_timeout_seconds", 180)
                    ),
                    max_retries=int(run_cfg.get("max_retries", 2)),
                )

                adapter = create_adapter_for_model(model)
                registry = ToolRegistry()
                engine = AgentExecutionEngine(adapter, registry, engine_cfg)

                outcome = await engine.execute(
                    session=session,
                    execution=execution,
                    task=task,
                    model=model,
                    tool_context=tool_context,
                    cancel_event=cancel_event,
                )

                tool_calls = list(
                    (
                        await session.scalars(
                            select(ToolCallRecord).where(
                                ToolCallRecord.execution_id == execution.id
                            )
                        )
                    ).all()
                )

                grading = self.grader.grade(execution, task, tool_calls, tool_context)
                eval_record = EvaluationResult(
                    execution_id=execution.id,
                    overall_score=grading.overall_score,
                    accuracy_score=grading.accuracy_score,
                    calculation_score=grading.calculation_score,
                    tool_use_score=grading.tool_use_score,
                    citation_score=grading.citation_score,
                    completeness_score=grading.completeness_score,
                    format_compliance_score=grading.format_compliance_score,
                    reliability_score=grading.reliability_score,
                    efficiency_score=grading.efficiency_score,
                    grading_weights=grading.grading_weights,
                    detailed_breakdown=grading.detailed_breakdown,
                    passed=grading.passed,
                )
                session.add(eval_record)

                detected_failures = self.failure_analyzer.analyze(
                    execution, task, tool_calls, grading
                )
                for df in detected_failures:
                    session.add(
                        FailureRecord(
                            execution_id=execution.id,
                            run_id=execution.run_id,
                            task_id=execution.task_id,
                            model_id=execution.model_id,
                            category=df.category,
                            severity=df.severity,
                            description=df.description,
                            evidence=df.evidence,
                            suggested_fix=df.suggested_fix,
                        )
                    )

                await session.commit()

                await live_event_bus.publish(
                    execution.run_id,
                    {
                        "run_id": execution.run_id,
                        "execution_id": execution.id,
                        "task_id": execution.task_id,
                        "model_id": execution.model_id,
                        "event_type": "EXECUTION_GRADED",
                        "status": outcome.status,
                        "summary": f"Graded {model.name} on {task.name}: {grading.overall_score}/100",
                        "output_metadata": {
                            "overall_score": grading.overall_score,
                            "passed": grading.passed,
                            "failure_count": len(detected_failures),
                        },
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                )
                return outcome.status

        if semaphore:
            async with semaphore:
                return await _inner()
        return await _inner()

    async def execute_run(
        self,
        run_id: str,
        session_factory: async_sessionmaker[AsyncSession],
        cancel_event: Optional[asyncio.Event] = None,
    ) -> None:
        cancel = cancel_event or asyncio.Event()
        self._cancel_events[run_id] = cancel
        settings = get_settings()

        async with session_factory() as session:
            run = await session.get(BenchmarkRun, run_id)
            if not run:
                return
            run.status = "running"
            run.started_at = datetime.now(timezone.utc)
            executions = list(
                (
                    await session.scalars(
                        select(TaskExecution).where(TaskExecution.run_id == run_id)
                    )
                ).all()
            )
            execution_ids = [e.id for e in executions]
            execution_mode = run.execution_mode
            await session.commit()

        await live_event_bus.publish(
            run_id,
            {
                "run_id": run_id,
                "event_type": "RUN_STARTED",
                "status": "running",
                "summary": f"Started benchmark run ({len(execution_ids)} executions, mode={execution_mode}).",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        statuses: List[str] = []
        if execution_mode == "sequential":
            for exec_id in execution_ids:
                if cancel.is_set():
                    break
                st = await self._run_single_execution(exec_id, session_factory, cancel)
                statuses.append(st)
                await self._update_run_progress(run_id, session_factory)
        else:
            sem = asyncio.Semaphore(settings.DEFAULT_CONCURRENCY_LIMIT)
            coros = [
                self._run_single_execution(exec_id, session_factory, cancel, sem)
                for exec_id in execution_ids
            ]
            statuses = list(await asyncio.gather(*coros))
            await self._update_run_progress(run_id, session_factory)

        async with session_factory() as session:
            run = await session.get(BenchmarkRun, run_id)
            if run:
                execs = list(
                    (
                        await session.scalars(
                            select(TaskExecution).where(TaskExecution.run_id == run_id)
                        )
                    ).all()
                )
                completed = sum(1 for e in execs if e.status == "completed")
                failed = sum(1 for e in execs if e.status in ("failed", "timeout"))
                run.completed_executions = completed
                run.failed_executions = failed
                if cancel.is_set():
                    run.status = "cancelled"
                elif completed == 0 and failed > 0:
                    run.status = "failed"
                else:
                    run.status = "completed"
                run.completed_at = datetime.now(timezone.utc)
                final_status = run.status
                await session.commit()
            else:
                final_status = "completed"

        event_type = (
            "RUN_CANCELLED"
            if final_status == "cancelled"
            else "RUN_FAILED"
            if final_status == "failed"
            else "RUN_COMPLETED"
        )
        await live_event_bus.publish(
            run_id,
            {
                "run_id": run_id,
                "event_type": event_type,
                "status": final_status,
                "summary": f"Benchmark run finished with status '{final_status}'.",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
        self._cancel_events.pop(run_id, None)
        self._background_tasks.pop(run_id, None)

    async def _update_run_progress(
        self, run_id: str, session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        async with session_factory() as session:
            run = await session.get(BenchmarkRun, run_id)
            if not run:
                return
            execs = list(
                (
                    await session.scalars(
                        select(TaskExecution).where(TaskExecution.run_id == run_id)
                    )
                ).all()
            )
            run.completed_executions = sum(1 for e in execs if e.status == "completed")
            run.failed_executions = sum(
                1 for e in execs if e.status in ("failed", "timeout")
            )
            await session.commit()


benchmark_orchestrator = BenchmarkOrchestrator()
