"""Unit tests for the automated weighted grading engine and 7-category failure analyzer."""

from app.db.models import BenchmarkTask, FailureRecord, TaskExecution, ToolCallRecord
from app.evaluation.failure_analyzer import FailureAnalyzer, build_failure_report_summary
from app.evaluation.grader import GradingEngine
from app.tools.base import DocumentPageData, ToolContext


def _make_context() -> ToolContext:
    return ToolContext(
        documents={
            "doc-1": [
                DocumentPageData(
                    document_id="doc-1",
                    filename="acme_fy2024.pdf",
                    page_number=1,
                    text="Reporting Period: FY2024. Total Revenue: $1,245.6 million. Net Income: $263.2 million.",
                )
            ]
        },
        document_meta={"doc-1": {"original_filename": "acme_fy2024.pdf", "page_count": 1}},
    )


def _make_task() -> BenchmarkTask:
    return BenchmarkTask(
        id="task-1",
        slug="test-task",
        name="Test Financial Task",
        category="calculation",
        description="desc",
        prompt_template="prompt",
        required_tools=["pdf_extractor", "python_calculator", "citation_verifier", "structured_output"],
        expected_schema={
            "required_keys": ["revenue", "net_profit_margin", "citations"],
            "output_format": "json",
        },
        ground_truth={
            "reporting_period": "FY2024",
            "numeric_values": {"revenue": 1245.6},
            "calculated_values": {"net_profit_margin": 0.2113},
            "min_citations": 1,
        },
        grading_weights={},
        numeric_tolerance=0.02,
    )


def test_grader_perfect_execution():
    task = _make_task()
    execution = TaskExecution(
        id="exec-1",
        run_id="run-1",
        task_id=task.id,
        model_id="model-1",
        status="completed",
        tool_call_count=4,
        retry_count=0,
        total_tokens=2200,
        final_output_text="FY2024 complete",
        final_output_json={
            "reporting_period": "FY2024",
            "revenue": 1245.6,
            "net_profit_margin": 0.2113,
            "citations": [
                {"filename": "acme_fy2024.pdf", "page_number": 1, "quote": "Total Revenue: $1,245.6 million"}
            ],
        },
    )
    tool_calls = [
        ToolCallRecord(execution_id="exec-1", tool_name=n, call_identifier=f"c{i}", arguments={}, result_payload={}, status="success", duration_ms=5, step_number=i)
        for i, n in enumerate(["pdf_extractor", "python_calculator", "citation_verifier", "structured_output"], start=1)
    ]
    grader = GradingEngine()
    outcome = grader.grade(execution, task, tool_calls, _make_context())
    assert outcome.overall_score == 100.0
    assert outcome.passed is True

    failures = FailureAnalyzer().analyze(execution, task, tool_calls, outcome)
    assert failures == []


def test_failure_analyzer_detects_all_failure_modes():
    task = _make_task()
    execution = TaskExecution(
        id="exec-bad",
        run_id="run-1",
        task_id=task.id,
        model_id="model-1",
        status="completed",
        tool_call_count=1,
        retry_count=1,
        total_tokens=3000,
        final_output_text="raw text without json",
        final_output_json={
            # Unit/scale mismatch: 1,245,600 instead of 1,245.6 (x1000)
            "revenue": 1245600.0,
            # Calculation error
            "net_profit_margin": 0.55,
            # Citation drift: quote not on page 1
            "citations": [{"filename": "acme_fy2024.pdf", "page_number": 1, "quote": "Revenue was $99B"}],
        },
    )
    # Missing python_calculator, citation_verifier, structured_output + 1 failed tool call
    tool_calls = [
        ToolCallRecord(
            execution_id="exec-bad",
            tool_name="pdf_extractor",
            call_identifier="c1",
            arguments={},
            result_payload={},
            status="error",
            error_message="Bad document_id",
            duration_ms=5,
            step_number=1,
        )
    ]

    grading = GradingEngine().grade(execution, task, tool_calls, _make_context())
    assert grading.passed is False
    detected = FailureAnalyzer().analyze(execution, task, tool_calls, grading)
    categories = {d.category for d in detected}

    assert "unit_scale_mismatch" in categories
    assert "calculation_error" in categories
    assert "citation_drift" in categories
    assert "tool_selection_failure" in categories
    assert "tool_execution_failure" in categories

    records = [
        FailureRecord(
            id=f"f-{i}",
            execution_id="exec-bad",
            run_id="run-1",
            task_id=task.id,
            model_id="model-1",
            category=d.category,
            severity=d.severity,
            description=d.description,
            evidence=d.evidence,
            suggested_fix=d.suggested_fix,
        )
        for i, d in enumerate(detected)
    ]
    report = build_failure_report_summary(1, 0, 1, records)
    assert report["total_failure_records"] == len(detected)
    assert "%" in report["summary_statement"]
