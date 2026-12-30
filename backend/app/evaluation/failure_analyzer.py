"""Automatic 7-category Failure Mode Analyzer and engineering recommendation generator."""

from dataclasses import dataclass
from typing import Any, Dict, List

from app.db.models import BenchmarkTask, FailureRecord, TaskExecution, ToolCallRecord
from app.evaluation.grader import GradingOutcome

FAILURE_CATEGORIES = (
    "unit_scale_mismatch",
    "calculation_error",
    "citation_drift",
    "tool_selection_failure",
    "tool_execution_failure",
    "missing_information",
    "output_formatting_failure",
)

SUGGESTED_FIXES: Dict[str, str] = {
    "unit_scale_mismatch": (
        "Enforce explicit unit normalization instructions (e.g., USD millions vs thousands) "
        "in the system prompt and validate numeric magnitudes against table headers."
    ),
    "calculation_error": (
        "Require all arithmetic and financial ratio computations to run through python_calculator "
        "with explicit intermediate variables rather than mental math."
    ),
    "citation_drift": (
        "Require the agent to invoke citation_verifier before finalizing and reject unverified page quotes."
    ),
    "tool_selection_failure": (
        "Clarify tool descriptions and add explicit tool-usage policy instructions for required tools."
    ),
    "tool_execution_failure": (
        "Tighten JSON schema parameter descriptions and add argument validation examples to reduce malformed tool calls."
    ),
    "missing_information": (
        "Add a pre-submission completeness checklist instructing the model to verify all required output keys."
    ),
    "output_formatting_failure": (
        "Require the structured_output tool for final formatting and enforce strict JSON / Markdown schema compliance."
    ),
}


@dataclass
class DetectedFailure:
    category: str
    severity: str
    description: str
    evidence: Dict[str, Any]
    suggested_fix: str


class FailureAnalyzer:
    """Categorizes execution and grading defects into the 7 canonical failure modes."""

    def analyze(
        self,
        execution: TaskExecution,
        task: BenchmarkTask,
        tool_calls: List[ToolCallRecord],
        grading: GradingOutcome,
    ) -> List[DetectedFailure]:
        failures: List[DetectedFailure] = []
        breakdown = grading.detailed_breakdown

        # 1. Unit/scale mismatches & calculation errors
        for check in breakdown.get("accuracy_checks", []):
            if not check.get("matched"):
                reason = str(check.get("reason") or "")
                if "unit_scale_mismatch" in reason:
                    failures.append(
                        DetectedFailure(
                            category="unit_scale_mismatch",
                            severity="high",
                            description=(
                                f"Field '{check['field']}' has a unit/scale mismatch: "
                                f"expected {check['expected']}, got {check['actual']} ({reason})."
                            ),
                            evidence=check,
                            suggested_fix=SUGGESTED_FIXES["unit_scale_mismatch"],
                        )
                    )
                elif reason == "missing":
                    failures.append(
                        DetectedFailure(
                            category="missing_information",
                            severity="high",
                            description=f"Required ground-truth field '{check['field']}' was not extracted.",
                            evidence=check,
                            suggested_fix=SUGGESTED_FIXES["missing_information"],
                        )
                    )

        for check in breakdown.get("calculation_checks", []):
            if not check.get("matched"):
                reason = str(check.get("reason") or "")
                if "unit_scale_mismatch" in reason:
                    failures.append(
                        DetectedFailure(
                            category="unit_scale_mismatch",
                            severity="high",
                            description=(
                                f"Calculated ratio '{check['field']}' has a unit/scale mismatch: "
                                f"expected {check['expected']}, got {check['actual']}."
                            ),
                            evidence=check,
                            suggested_fix=SUGGESTED_FIXES["unit_scale_mismatch"],
                        )
                    )
                else:
                    failures.append(
                        DetectedFailure(
                            category="calculation_error",
                            severity="high",
                            description=(
                                f"Incorrect calculation for '{check['field']}': "
                                f"expected {check['expected']}, got {check['actual']}."
                            ),
                            evidence=check,
                            suggested_fix=SUGGESTED_FIXES["calculation_error"],
                        )
                    )

        # 3. Citation drift
        unverified_citations = [
            r for r in breakdown.get("citation_results", []) if not r.get("verified")
        ]
        if unverified_citations:
            failures.append(
                DetectedFailure(
                    category="citation_drift",
                    severity="high",
                    description=(
                        f"{len(unverified_citations)} citation(s) could not be verified "
                        f"against the cited document page."
                    ),
                    evidence={"unverified": unverified_citations[:5]},
                    suggested_fix=SUGGESTED_FIXES["citation_drift"],
                )
            )

        # 4. Tool selection failures
        missing_tools = breakdown.get("missing_tools", [])
        if missing_tools:
            failures.append(
                DetectedFailure(
                    category="tool_selection_failure",
                    severity="medium",
                    description=f"Model failed to invoke required tool(s): {', '.join(missing_tools)}.",
                    evidence={
                        "missing_tools": missing_tools,
                        "used_tools": breakdown.get("used_tools", []),
                    },
                    suggested_fix=SUGGESTED_FIXES["tool_selection_failure"],
                )
            )

        # 5. Tool execution failures
        failed_calls = breakdown.get("failed_tool_calls", [])
        if failed_calls:
            failures.append(
                DetectedFailure(
                    category="tool_execution_failure",
                    severity="medium",
                    description=f"{len(failed_calls)} tool call(s) failed during execution.",
                    evidence={"failed_tool_calls": failed_calls[:5]},
                    suggested_fix=SUGGESTED_FIXES["tool_execution_failure"],
                )
            )

        # 6. Missing information (schema keys)
        missing_keys = breakdown.get("missing_keys", [])
        if missing_keys:
            failures.append(
                DetectedFailure(
                    category="missing_information",
                    severity="medium",
                    description=f"Final output is missing required field(s): {', '.join(missing_keys)}.",
                    evidence={"missing_keys": missing_keys},
                    suggested_fix=SUGGESTED_FIXES["missing_information"],
                )
            )

        # 7. Output formatting failures
        format_issues = breakdown.get("format_issues", [])
        if format_issues:
            failures.append(
                DetectedFailure(
                    category="output_formatting_failure",
                    severity="medium",
                    description="; ".join(format_issues),
                    evidence={"format_issues": format_issues},
                    suggested_fix=SUGGESTED_FIXES["output_formatting_failure"],
                )
            )

        # If execution itself crashed without any specific categorized defect, record tool/runtime failure
        if execution.status != "completed" and not failures:
            failures.append(
                DetectedFailure(
                    category="tool_execution_failure",
                    severity="high",
                    description=execution.error_message or f"Execution ended with status '{execution.status}'.",
                    evidence={"status": execution.status, "error": execution.error_message},
                    suggested_fix="Inspect trajectory error events, API key configuration, and timeout settings.",
                )
            )

        return failures


def build_failure_report_summary(
    total_executions: int,
    successful_executions: int,
    failed_executions: int,
    records: List[FailureRecord],
) -> Dict[str, Any]:
    """Generate aggregated failure percentages, examples, and human-readable narrative."""
    counts: Dict[str, int] = {cat: 0 for cat in FAILURE_CATEGORIES}
    examples: Dict[str, List[Dict[str, Any]]] = {cat: [] for cat in FAILURE_CATEGORIES}

    for rec in records:
        cat = rec.category if rec.category in counts else "tool_execution_failure"
        counts[cat] += 1
        if len(examples[cat]) < 3:
            examples[cat].append(
                {
                    "id": rec.id,
                    "execution_id": rec.execution_id,
                    "model_id": rec.model_id,
                    "task_id": rec.task_id,
                    "severity": rec.severity,
                    "description": rec.description,
                    "evidence": rec.evidence,
                    "suggested_fix": rec.suggested_fix,
                }
            )

    total_failure_records = sum(counts.values())
    distribution = []
    for cat in FAILURE_CATEGORIES:
        cnt = counts[cat]
        pct = round((cnt / total_failure_records) * 100.0, 1) if total_failure_records > 0 else 0.0
        distribution.append(
            {
                "category": cat,
                "count": cnt,
                "percentage": pct,
                "suggested_fix": SUGGESTED_FIXES[cat],
                "examples": examples[cat],
            }
        )

    distribution_sorted = sorted(distribution, key=lambda x: x["count"], reverse=True)
    top_parts = [
        f"{item['percentage']}% were {item['category'].replace('_', ' ')}"
        for item in distribution_sorted
        if item["count"] > 0
    ][:3]
    if top_parts:
        summary_statement = (
            "Across recorded failure events, " + ", ".join(top_parts) + "."
        )
    else:
        summary_statement = "No failure modes have been recorded for the selected filters."

    return {
        "total_executions": total_executions,
        "successful_executions": successful_executions,
        "failed_executions": failed_executions,
        "total_failure_records": total_failure_records,
        "summary_statement": summary_statement,
        "distribution": distribution_sorted,
    }
