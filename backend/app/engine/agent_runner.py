"""Multi-step agent execution engine with tool calling, retries, timeouts, and cost tracking."""

import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.base import (
    BaseModelAdapter,
    ModelMessage,
    ModelResponse,
    ProviderAuthError,
    ProviderError,
)
from app.db.models import BenchmarkTask, ModelConfig, TaskExecution
from app.engine.trajectory_logger import TrajectoryLogger
from app.tools.base import ToolContext
from app.tools.registry import ToolRegistry

SYSTEM_PROMPT = (
    "You are an expert financial and analytical AI agent being evaluated on multi-step tool use. "
    "Use the provided tools accurately: inspect documents with pdf_extractor or file_search, "
    "perform all mathematical calculations with python_calculator, verify citations with "
    "citation_verifier, and format your final response with structured_output. "
    "Always cite exact document filenames and 1-based page numbers. "
    "Do not fabricate figures that are not supported by the documents."
)


def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    """Best-effort extraction of a JSON object from raw model text or fenced code blocks."""
    if not text or not text.strip():
        return None
    stripped = text.strip()
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, re.DOTALL)
    if fence_match:
        try:
            parsed = json.loads(fence_match.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    brace_start = stripped.find("{")
    brace_end = stripped.rfind("}")
    if brace_start != -1 and brace_end > brace_start:
        try:
            parsed = json.loads(stripped[brace_start : brace_end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return None


@dataclass
class AgentExecutionConfig:
    max_tool_calls: int = 12
    max_steps: int = 16
    execution_timeout_seconds: int = 180
    max_retries: int = 2
    retry_base_delay_seconds: float = 0.5


@dataclass
class AgentExecutionOutcome:
    status: str
    step_count: int = 0
    tool_call_count: int = 0
    retry_count: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    duration_seconds: float = 0.0
    final_output_text: str = ""
    final_output_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    used_tools: List[str] = field(default_factory=list)
    tool_errors: List[Dict[str, Any]] = field(default_factory=list)


class AgentExecutionEngine:
    """Executes a single (task, model) pair through a controlled multi-step tool loop."""

    def __init__(
        self,
        adapter: BaseModelAdapter,
        registry: ToolRegistry,
        config: Optional[AgentExecutionConfig] = None,
    ) -> None:
        self.adapter = adapter
        self.registry = registry
        self.config = config or AgentExecutionConfig()

    def _build_initial_messages(
        self, task: BenchmarkTask, tool_context: ToolContext
    ) -> List[ModelMessage]:
        doc_lines = []
        for doc_id, meta in tool_context.document_meta.items():
            fname = meta.get("original_filename", meta.get("filename", doc_id))
            pages = meta.get("page_count", len(tool_context.documents.get(doc_id, [])))
            doc_lines.append(f"- {fname} (document_id={doc_id}, pages={pages})")
        docs_block = "\n".join(doc_lines) if doc_lines else "No documents attached."

        user_prompt = (
            f"Task: {task.name}\n\n"
            f"Instructions:\n{task.prompt_template}\n\n"
            f"Available Documents:\n{docs_block}\n\n"
            f"Required Tools: {', '.join(task.required_tools) if task.required_tools else 'As needed'}\n"
            f"When finished, provide a concise final answer containing the verified structured JSON."
        )
        return [
            ModelMessage(role="system", content=SYSTEM_PROMPT),
            ModelMessage(role="user", content=user_prompt),
        ]

    async def _call_model_with_retries(
        self,
        messages: List[ModelMessage],
        tool_schemas: List[Dict[str, Any]],
        logger: TrajectoryLogger,
        outcome: AgentExecutionOutcome,
    ) -> ModelResponse:
        attempt = 0
        while True:
            try:
                return await self.adapter.generate(messages, tool_schemas)
            except ProviderAuthError:
                raise
            except ProviderError as exc:
                if not exc.retryable or attempt >= self.config.max_retries:
                    raise
                attempt += 1
                outcome.retry_count += 1
                delay = self.config.retry_base_delay_seconds * (2 ** (attempt - 1))
                await logger.log_event(
                    "RETRY_ATTEMPT",
                    f"Retrying model call (attempt {attempt}/{self.config.max_retries}) after transient error.",
                    status="warning",
                    input_metadata={"attempt": attempt, "delay_seconds": delay},
                    error_details=str(exc),
                )
                await asyncio.sleep(delay)

    async def execute(
        self,
        session: AsyncSession,
        execution: TaskExecution,
        task: BenchmarkTask,
        model: ModelConfig,
        tool_context: ToolContext,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> AgentExecutionOutcome:
        logger = TrajectoryLogger(
            session,
            run_id=execution.run_id,
            execution_id=execution.id,
            task_id=task.id,
            model_id=model.id,
        )
        outcome = AgentExecutionOutcome(status="running")
        start_time = time.perf_counter()
        execution.status = "running"
        execution.started_at = datetime.now(timezone.utc)
        await session.flush()

        await logger.log_event(
            "TASK_INITIATED",
            f"Initiated task '{task.name}' on model '{model.name}' ({model.model_identifier}).",
            input_metadata={
                "task_slug": task.slug,
                "provider": model.provider,
                "model_identifier": model.model_identifier,
                "document_count": len(tool_context.documents),
                "max_tool_calls": self.config.max_tool_calls,
            },
        )

        messages = self._build_initial_messages(task, tool_context)
        tool_schemas = self.registry.get_model_schemas()
        last_structured_data: Optional[Dict[str, Any]] = None

        try:
            async with asyncio.timeout(self.config.execution_timeout_seconds):
                while outcome.step_count < self.config.max_steps:
                    if cancel_event and cancel_event.is_set():
                        outcome.status = "cancelled"
                        outcome.error_message = "Execution cancelled by user."
                        await logger.log_event(
                            "ERROR",
                            "Execution cancelled by user.",
                            status="cancelled",
                            error_details=outcome.error_message,
                        )
                        break

                    outcome.step_count += 1
                    await logger.log_event(
                        "MODEL_REQUEST",
                        f"Step {outcome.step_count}: Sending {len(messages)} messages to {model.model_identifier}.",
                        input_metadata={
                            "step": outcome.step_count,
                            "message_count": len(messages),
                            "tool_count": len(tool_schemas),
                        },
                    )

                    response = await self._call_model_with_retries(
                        messages, tool_schemas, logger, outcome
                    )

                    step_cost = self.adapter.estimate_cost(response.usage)
                    outcome.prompt_tokens += response.usage.prompt_tokens
                    outcome.completion_tokens += response.usage.completion_tokens
                    outcome.total_tokens += response.usage.total_tokens
                    outcome.estimated_cost_usd = round(
                        outcome.estimated_cost_usd + step_cost, 6
                    )

                    await logger.log_event(
                        "MODEL_RESPONSE",
                        (
                            f"Step {outcome.step_count}: Model responded with "
                            f"{len(response.tool_calls)} tool call(s)."
                            if response.tool_calls
                            else f"Step {outcome.step_count}: Model produced final response."
                        ),
                        output_metadata={
                            "finish_reason": response.finish_reason,
                            "tool_call_count": len(response.tool_calls),
                            "prompt_tokens": response.usage.prompt_tokens,
                            "completion_tokens": response.usage.completion_tokens,
                            "total_tokens": response.usage.total_tokens,
                            "step_cost_usd": step_cost,
                            "text_preview": response.content[:240],
                        },
                        duration_ms=response.latency_ms,
                    )

                    messages.append(
                        ModelMessage(
                            role="assistant",
                            content=response.content,
                            tool_calls=response.tool_calls,
                        )
                    )

                    if not response.tool_calls:
                        outcome.final_output_text = response.content
                        parsed_json = extract_json_from_text(response.content)
                        outcome.final_output_json = parsed_json or last_structured_data
                        outcome.status = "completed"
                        await logger.log_event(
                            "FINAL_ANSWER",
                            "Agent completed task and produced final output.",
                            output_metadata={
                                "has_structured_json": outcome.final_output_json is not None,
                                "output_length": len(outcome.final_output_text),
                                "total_tokens": outcome.total_tokens,
                                "estimated_cost_usd": outcome.estimated_cost_usd,
                            },
                        )
                        break

                    for tc in response.tool_calls:
                        if outcome.tool_call_count >= self.config.max_tool_calls:
                            outcome.status = "failed"
                            outcome.error_message = (
                                f"Exceeded maximum allowed tool calls ({self.config.max_tool_calls})."
                            )
                            await logger.log_event(
                                "ERROR",
                                outcome.error_message,
                                status="error",
                                error_details=outcome.error_message,
                            )
                            break

                        outcome.tool_call_count += 1
                        outcome.used_tools.append(tc.name)
                        await logger.log_event(
                            "TOOL_SELECTED",
                            f"Selected tool '{tc.name}'.",
                            input_metadata={
                                "tool_name": tc.name,
                                "call_id": tc.id,
                                "arguments": tc.arguments,
                            },
                        )

                        tool_start = time.perf_counter()
                        tool_result = await self.registry.execute(
                            tc.name, tc.arguments, tool_context
                        )
                        tool_ms = int((time.perf_counter() - tool_start) * 1000)
                        payload = tool_result.to_payload()

                        await logger.log_tool_call(
                            tool_name=tc.name,
                            call_identifier=tc.id,
                            arguments=tc.arguments,
                            result_payload=payload,
                            status="success" if tool_result.success else "error",
                            duration_ms=tool_ms,
                            step_number=outcome.step_count,
                            error_message=tool_result.error or None,
                        )

                        if tool_result.success:
                            if tc.name == "structured_output" and isinstance(
                                tool_result.data.get("structured_data"), dict
                            ):
                                last_structured_data = tool_result.data["structured_data"]
                            await logger.log_event(
                                "TOOL_RESPONSE",
                                f"Tool '{tc.name}' succeeded in {tool_ms}ms.",
                                output_metadata={
                                    "tool_name": tc.name,
                                    "call_id": tc.id,
                                    "success": True,
                                },
                                duration_ms=tool_ms,
                            )
                        else:
                            outcome.tool_errors.append(
                                {
                                    "tool_name": tc.name,
                                    "arguments": tc.arguments,
                                    "error": tool_result.error,
                                }
                            )
                            await logger.log_event(
                                "TOOL_ERROR",
                                f"Tool '{tc.name}' failed: {tool_result.error}",
                                status="error",
                                input_metadata={"tool_name": tc.name, "arguments": tc.arguments},
                                error_details=tool_result.error,
                                duration_ms=tool_ms,
                            )

                        messages.append(
                            ModelMessage(
                                role="tool",
                                content=json.dumps(payload),
                                tool_call_id=tc.id,
                                tool_name=tc.name,
                            )
                        )

                    if outcome.status == "failed":
                        break
                else:
                    outcome.status = "failed"
                    outcome.error_message = (
                        f"Reached maximum execution steps ({self.config.max_steps}) without final answer."
                    )
                    await logger.log_event(
                        "ERROR",
                        outcome.error_message,
                        status="error",
                        error_details=outcome.error_message,
                    )

        except TimeoutError:
            outcome.status = "timeout"
            outcome.error_message = (
                f"Execution timed out after {self.config.execution_timeout_seconds}s."
            )
            await logger.log_event(
                "ERROR",
                outcome.error_message,
                status="timeout",
                error_details=outcome.error_message,
            )
        except Exception as exc:
            outcome.status = "failed"
            outcome.error_message = str(exc)
            await logger.log_event(
                "ERROR",
                f"Execution failed: {exc}",
                status="error",
                error_details=str(exc),
            )

        outcome.duration_seconds = round(time.perf_counter() - start_time, 3)

        execution.status = outcome.status
        execution.step_count = outcome.step_count
        execution.tool_call_count = outcome.tool_call_count
        execution.retry_count = outcome.retry_count
        execution.prompt_tokens = outcome.prompt_tokens
        execution.completion_tokens = outcome.completion_tokens
        execution.total_tokens = outcome.total_tokens
        execution.estimated_cost_usd = outcome.estimated_cost_usd
        execution.duration_seconds = outcome.duration_seconds
        execution.final_output_text = outcome.final_output_text
        execution.final_output_json = outcome.final_output_json
        execution.error_message = outcome.error_message
        execution.completed_at = datetime.now(timezone.utc)
        await session.commit()

        return outcome
