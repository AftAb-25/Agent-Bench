"""Trajectory event logger and live SSE pub/sub broadcaster."""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact_secrets
from app.db.models import ExecutionEvent, ToolCallRecord


class LiveEventBus:
    """In-process pub/sub bus powering real-time SSE streams per benchmark run."""

    def __init__(self) -> None:
        self._subscribers: Dict[str, List[asyncio.Queue[Dict[str, Any]]]] = defaultdict(list)

    def subscribe(self, run_id: str) -> asyncio.Queue[Dict[str, Any]]:
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=256)
        self._subscribers[run_id].append(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue[Dict[str, Any]]) -> None:
        if run_id in self._subscribers and queue in self._subscribers[run_id]:
            self._subscribers[run_id].remove(queue)
        if run_id in self._subscribers and not self._subscribers[run_id]:
            del self._subscribers[run_id]

    async def publish(self, run_id: str, payload: Dict[str, Any]) -> None:
        for queue in list(self._subscribers.get(run_id, [])):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                pass

    async def stream(self, run_id: str) -> AsyncGenerator[Dict[str, Any], None]:
        queue = self.subscribe(run_id)
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield event
                    if event.get("event_type") in ("RUN_COMPLETED", "RUN_FAILED", "RUN_CANCELLED"):
                        break
                except asyncio.TimeoutError:
                    yield {
                        "event_type": "HEARTBEAT",
                        "run_id": run_id,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
        finally:
            self.unsubscribe(run_id, queue)


live_event_bus = LiveEventBus()


class TrajectoryLogger:
    """Records observable execution events and tool calls to PostgreSQL and SSE."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        run_id: str,
        execution_id: str,
        task_id: str,
        model_id: str,
        event_bus: LiveEventBus = live_event_bus,
    ) -> None:
        self.session = session
        self.run_id = run_id
        self.execution_id = execution_id
        self.task_id = task_id
        self.model_id = model_id
        self.event_bus = event_bus
        self._sequence = 0

    async def log_event(
        self,
        event_type: str,
        summary: str,
        *,
        status: str = "ok",
        input_metadata: Optional[Dict[str, Any]] = None,
        output_metadata: Optional[Dict[str, Any]] = None,
        error_details: Optional[str] = None,
        duration_ms: Optional[int] = None,
    ) -> ExecutionEvent:
        self._sequence += 1
        safe_summary = redact_secrets(summary)
        safe_error = redact_secrets(error_details) if error_details else None

        event = ExecutionEvent(
            execution_id=self.execution_id,
            task_id=self.task_id,
            model_id=self.model_id,
            sequence_number=self._sequence,
            event_type=event_type,
            status=status,
            summary=safe_summary,
            input_metadata=input_metadata or {},
            output_metadata=output_metadata or {},
            error_details=safe_error,
            duration_ms=duration_ms,
        )
        self.session.add(event)
        await self.session.flush()

        await self.event_bus.publish(
            self.run_id,
            {
                "id": event.id,
                "run_id": self.run_id,
                "execution_id": self.execution_id,
                "task_id": self.task_id,
                "model_id": self.model_id,
                "sequence_number": event.sequence_number,
                "event_type": event.event_type,
                "status": event.status,
                "summary": event.summary,
                "input_metadata": event.input_metadata,
                "output_metadata": event.output_metadata,
                "error_details": event.error_details,
                "duration_ms": event.duration_ms,
                "timestamp": event.created_at.isoformat() if event.created_at else datetime.now(timezone.utc).isoformat(),
            },
        )
        return event

    async def log_tool_call(
        self,
        *,
        tool_name: str,
        call_identifier: str,
        arguments: Dict[str, Any],
        result_payload: Dict[str, Any],
        status: str,
        duration_ms: int,
        step_number: int,
        error_message: Optional[str] = None,
    ) -> ToolCallRecord:
        record = ToolCallRecord(
            execution_id=self.execution_id,
            tool_name=tool_name,
            call_identifier=call_identifier,
            arguments=arguments,
            result_payload=result_payload,
            status=status,
            error_message=redact_secrets(error_message) if error_message else None,
            duration_ms=duration_ms,
            step_number=step_number,
        )
        self.session.add(record)
        await self.session.flush()
        return record
