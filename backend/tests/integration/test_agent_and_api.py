"""Integration tests for AgentExecutionEngine retries, tool loops, and REST APIs."""

import json
import pytest
from sqlalchemy import select

from app.adapters.base import ModelResponse, ProviderRateLimitError, TokenUsage, ToolCallRequest
from app.db.models import BenchmarkRun, BenchmarkTask, ExecutionEvent, ModelConfig, TaskExecution
from app.engine.agent_runner import AgentExecutionConfig, AgentExecutionEngine
from app.tools.base import DocumentPageData, ToolContext
from app.tools.registry import ToolRegistry
from tests.conftest import ScriptedMockAdapter


@pytest.mark.asyncio
async def test_agent_engine_multi_tool_loop_with_retry(db_session_factory):
    async with db_session_factory() as session:
        model = await session.scalar(select(ModelConfig).limit(1))
        task = await session.scalar(
            select(BenchmarkTask).where(BenchmarkTask.slug == "financial-information-extraction")
        )
        run = BenchmarkRun(
            name="Integration Run",
            status="running",
            execution_mode="sequential",
            selected_model_ids=[model.id],
            selected_task_ids=[task.id],
            document_ids=[],
            run_config={},
            total_executions=1,
        )
        session.add(run)
        await session.flush()

        execution = TaskExecution(run_id=run.id, task_id=task.id, model_id=model.id)
        session.add(execution)
        await session.commit()

        final_payload = {
            "reporting_period": "FY2024",
            "revenue": 1245.6,
            "expenses": 982.4,
            "net_income": 263.2,
            "total_assets": 3420.0,
            "total_liabilities": 1850.0,
            "citations": [
                {"filename": "acme.pdf", "page_number": 1, "quote": "Total Revenue: $1,245.6 million"}
            ],
        }

        adapter = ScriptedMockAdapter(
            model.model_identifier,
            responses=[
                # Simulate transient rate limit -> should retry automatically
                ProviderRateLimitError("429 Too Many Requests", retryable=True, status_code=429),
                ModelResponse(
                    content="Extracting PDF content.",
                    tool_calls=[ToolCallRequest(id="call_1", name="pdf_extractor", arguments={})],
                    usage=TokenUsage(prompt_tokens=200, completion_tokens=50, total_tokens=250),
                ),
                ModelResponse(
                    content="Verifying citations.",
                    tool_calls=[
                        ToolCallRequest(
                            id="call_2",
                            name="citation_verifier",
                            arguments={"citations": final_payload["citations"]},
                        )
                    ],
                    usage=TokenUsage(prompt_tokens=300, completion_tokens=60, total_tokens=360),
                ),
                ModelResponse(
                    content=json.dumps(final_payload),
                    tool_calls=[],
                    usage=TokenUsage(prompt_tokens=350, completion_tokens=120, total_tokens=470),
                ),
            ],
        )

        ctx = ToolContext(
            documents={
                "d1": [
                    DocumentPageData(
                        document_id="d1",
                        filename="acme.pdf",
                        page_number=1,
                        text="Reporting Period: FY2024. Total Revenue: $1,245.6 million.",
                    )
                ]
            },
            document_meta={"d1": {"original_filename": "acme.pdf", "page_count": 1}},
            expected_schema=task.expected_schema,
        )

        engine = AgentExecutionEngine(
            adapter,
            ToolRegistry(),
            AgentExecutionConfig(max_tool_calls=6, max_retries=2, retry_base_delay_seconds=0.01),
        )
        outcome = await engine.execute(session, execution, task, model, ctx)

        assert outcome.status == "completed"
        assert outcome.retry_count == 1
        assert outcome.tool_call_count == 2
        assert outcome.total_tokens == 1080
        assert outcome.final_output_json["revenue"] == 1245.6

        events = list(
            (
                await session.scalars(
                    select(ExecutionEvent)
                    .where(ExecutionEvent.execution_id == execution.id)
                    .order_by(ExecutionEvent.sequence_number)
                )
            ).all()
        )
        event_types = [e.event_type for e in events]
        assert "TASK_INITIATED" in event_types
        assert "RETRY_ATTEMPT" in event_types
        assert "TOOL_SELECTED" in event_types
        assert "TOOL_RESPONSE" in event_types
        assert "FINAL_ANSWER" in event_types


@pytest.mark.asyncio
async def test_api_models_tasks_and_pdf_upload_validation(api_client):
    health = await api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    models = await api_client.get("/api/v1/models")
    assert models.status_code == 200
    assert len(models.json()) == 3

    tasks = await api_client.get("/api/v1/tasks")
    assert tasks.status_code == 200
    assert len(tasks.json()) == 4

    # Reject non-PDF upload
    bad_upload = await api_client.post(
        "/api/v1/documents/upload",
        files={"file": ("evil.txt", b"not a pdf", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # Reject fake .pdf without %PDF- signature
    fake_pdf = await api_client.post(
        "/api/v1/documents/upload",
        files={"file": ("fake.pdf", b"<html>not pdf</html>", "application/pdf")},
    )
    assert fake_pdf.status_code == 400
