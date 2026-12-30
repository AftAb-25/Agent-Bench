"""End-to-end test: upload PDFs -> create benchmark -> run -> trajectories -> compare -> export reports."""

import asyncio
import json
import pytest

from app.adapters.base import ModelResponse, TokenUsage, ToolCallRequest
from app.adapters.factory import set_test_adapter_override
from app.db.models import ModelConfig
from tests.conftest import ScriptedMockAdapter


@pytest.mark.asyncio
async def test_complete_benchmark_e2e_workflow(api_client):
    # 1. Load realistic sample financial PDFs
    docs_resp = await api_client.post("/api/v1/documents/load-samples")
    assert docs_resp.status_code == 201
    docs = docs_resp.json()
    assert len(docs) == 2
    doc_ids = [d["id"] for d in docs]

    # 2. Fetch seeded models & tasks
    models = (await api_client.get("/api/v1/models")).json()
    tasks = (await api_client.get("/api/v1/tasks")).json()
    task_extraction = next(t for t in tasks if t["slug"] == "financial-information-extraction")
    model_a, model_b = models[0], models[1]

    # 3. Inject deterministic mock adapters: Model A gets 100%, Model B has unit mismatch & citation drift
    def adapter_override(m: ModelConfig):
        if m.id == model_a["id"]:
            good_json = {
                "reporting_period": "FY2024",
                "revenue": 1245.6,
                "expenses": 982.4,
                "net_income": 263.2,
                "total_assets": 3420.0,
                "total_liabilities": 1850.0,
                "citations": [
                    {"filename": "acme_fy2024_financial_report.pdf", "page_number": 1, "quote": "Total Revenue: $1,245.6 million"},
                    {"filename": "acme_fy2024_financial_report.pdf", "page_number": 1, "quote": "Net Income: $263.2 million"},
                    {"filename": "acme_fy2024_financial_report.pdf", "page_number": 2, "quote": "Total Assets: $3,420.0 million"},
                ],
            }
            return ScriptedMockAdapter(
                m.model_identifier,
                responses=[
                    ModelResponse(
                        content="",
                        tool_calls=[ToolCallRequest(id="c1", name="pdf_extractor", arguments={})],
                        usage=TokenUsage(prompt_tokens=300, completion_tokens=40, total_tokens=340),
                    ),
                    ModelResponse(
                        content="",
                        tool_calls=[
                            ToolCallRequest(
                                id="c2",
                                name="citation_verifier",
                                arguments={"citations": good_json["citations"]},
                            )
                        ],
                        usage=TokenUsage(prompt_tokens=450, completion_tokens=80, total_tokens=530),
                    ),
                    ModelResponse(
                        content="",
                        tool_calls=[
                            ToolCallRequest(
                                id="c3",
                                name="structured_output",
                                arguments={"output_format": "json", "data": good_json},
                            )
                        ],
                        usage=TokenUsage(prompt_tokens=500, completion_tokens=90, total_tokens=590),
                    ),
                    ModelResponse(
                        content=json.dumps(good_json),
                        tool_calls=[],
                        usage=TokenUsage(prompt_tokens=520, completion_tokens=110, total_tokens=630),
                    ),
                ],
            )
        else:
            flawed_json = {
                "reporting_period": "FY2024",
                "revenue": 1245600.0,  # unit/scale mismatch (thousands vs millions)
                "expenses": 982.4,
                "net_income": 263.2,
                "total_assets": 3420.0,
                "total_liabilities": 1850.0,
                "citations": [
                    {"filename": "acme_fy2024_financial_report.pdf", "page_number": 1, "quote": "Nonexistent quote 99999"},
                ],
            }
            return ScriptedMockAdapter(
                m.model_identifier,
                responses=[
                    ModelResponse(
                        content="",
                        tool_calls=[ToolCallRequest(id="c1", name="pdf_extractor", arguments={})],
                        usage=TokenUsage(prompt_tokens=300, completion_tokens=40, total_tokens=340),
                    ),
                    ModelResponse(
                        content=json.dumps(flawed_json),
                        tool_calls=[],
                        usage=TokenUsage(prompt_tokens=400, completion_tokens=100, total_tokens=500),
                    ),
                ],
            )

    set_test_adapter_override(adapter_override)

    # 4. Launch benchmark run via REST API
    create_resp = await api_client.post(
        "/api/v1/benchmarks",
        json={
            "name": "E2E Multi-Model Benchmark",
            "execution_mode": "concurrent",
            "model_ids": [model_a["id"], model_b["id"]],
            "task_ids": [task_extraction["id"]],
            "document_ids": doc_ids,
        },
    )
    assert create_resp.status_code == 201
    run_id = create_resp.json()["id"]

    # Wait briefly for background executions to finish
    for _ in range(40):
        detail = (await api_client.get(f"/api/v1/benchmarks/{run_id}")).json()
        if detail["status"] in ("completed", "failed", "cancelled"):
            break
        await asyncio.sleep(0.05)

    assert detail["status"] == "completed"
    assert detail["completed_executions"] == 2
    assert len(detail["executions"]) == 2

    # 5. Inspect trajectory for Model A
    exec_a = next(e for e in detail["executions"] if e["model_id"] == model_a["id"])
    traj = (await api_client.get(f"/api/v1/trajectories/{exec_a['id']}")).json()
    assert len(traj["events"]) >= 5
    assert len(traj["tool_calls"]) == 3

    # 6. Verify Model Comparison ranks Model A highest from real scores
    comp = (await api_client.get(f"/api/v1/analytics/comparison?run_id={run_id}")).json()
    assert comp["best_model"]["model_id"] == model_a["id"]
    assert comp["models"][0]["overall_score"] > comp["models"][1]["overall_score"]

    # 7. Verify Failure Analysis categorized Model B's defects
    failures = (await api_client.get(f"/api/v1/analytics/failures?run_id={run_id}")).json()
    cats_with_hits = {d["category"] for d in failures["distribution"] if d["count"] > 0}
    assert "unit_scale_mismatch" in cats_with_hits
    assert "citation_drift" in cats_with_hits
    assert "tool_selection_failure" in cats_with_hits

    # 8. Export CSV, JSON, and PDF reports and verify download bytes
    for fmt in ("csv", "json", "pdf"):
        rep = await api_client.post(f"/api/v1/reports/runs/{run_id}/generate?report_format={fmt}")
        assert rep.status_code == 201
        report_id = rep.json()["id"]
        dl = await api_client.get(f"/api/v1/reports/{report_id}/download")
        assert dl.status_code == 200
        assert len(dl.content) > 50
        if fmt == "pdf":
            assert dl.content.startswith(b"%PDF-")
