"""Automated weighted 0-100 grading engine across 8 evaluation dimensions."""

import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from app.db.models import BenchmarkTask, TaskExecution, ToolCallRecord
from app.tools.base import ToolContext
from app.tools.citation_verifier import verify_single_citation

DEFAULT_WEIGHTS: Dict[str, float] = {
    "accuracy": 25.0,
    "calculation": 15.0,
    "tool_use": 12.0,
    "citation": 15.0,
    "completeness": 13.0,
    "format_compliance": 8.0,
    "reliability": 7.0,
    "efficiency": 5.0,
}


def _to_float(val: Any) -> Optional[float]:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    if isinstance(val, str):
        cleaned = re.sub(r"[$,%\s,]", "", val)
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _compare_numeric(
    actual: Optional[float], expected: float, tolerance: float
) -> Tuple[bool, Optional[str]]:
    """Return (is_match, mismatch_reason) with unit/scale mismatch detection."""
    if actual is None:
        return False, "missing"
    if expected == 0:
        return abs(actual) <= tolerance, None if abs(actual) <= tolerance else "value_mismatch"

    rel_err = abs(actual - expected) / abs(expected)
    if rel_err <= tolerance:
        return True, None

    # Detect common unit/scale mismatches (x1000, /1000, x100, /100, x1e6, /1e6)
    ratio = abs(actual / expected) if expected != 0 else 0.0
    for scale in (1000.0, 0.001, 100.0, 0.01, 1_000_000.0, 1e-6):
        if abs(ratio - scale) / scale <= 0.05:
            return False, f"unit_scale_mismatch (factor ~{scale:g})"
    return False, f"value_mismatch (rel_err={rel_err:.4f})"


@dataclass
class GradingOutcome:
    overall_score: float
    accuracy_score: float
    calculation_score: float
    tool_use_score: float
    citation_score: float
    completeness_score: float
    format_compliance_score: float
    reliability_score: float
    efficiency_score: float
    grading_weights: Dict[str, float]
    detailed_breakdown: Dict[str, Any] = field(default_factory=dict)
    passed: bool = False


class GradingEngine:
    """Deterministic multi-dimensional grader for agent task executions."""

    def grade(
        self,
        execution: TaskExecution,
        task: BenchmarkTask,
        tool_calls: List[ToolCallRecord],
        tool_context: ToolContext,
    ) -> GradingOutcome:
        weights = dict(DEFAULT_WEIGHTS)
        if isinstance(task.grading_weights, dict) and task.grading_weights:
            weights.update({k: float(v) for k, v in task.grading_weights.items() if k in DEFAULT_WEIGHTS})
        total_weight = sum(weights.values()) or 100.0

        output_json = execution.final_output_json if isinstance(execution.final_output_json, dict) else {}
        output_text = execution.final_output_text or ""
        ground_truth = task.ground_truth if isinstance(task.ground_truth, dict) else {}
        expected_schema = task.expected_schema if isinstance(task.expected_schema, dict) else {}
        tolerance = float(task.numeric_tolerance or 0.02)

        # 1. Accuracy (extracted ground-truth values + reporting period + keywords)
        accuracy_checks: List[Dict[str, Any]] = []
        gt_numeric = ground_truth.get("numeric_values", {})
        if isinstance(gt_numeric, dict):
            for key, expected_val in gt_numeric.items():
                actual_val = _to_float(output_json.get(key))
                matched, reason = _compare_numeric(actual_val, float(expected_val), tolerance)
                accuracy_checks.append(
                    {
                        "field": key,
                        "expected": expected_val,
                        "actual": actual_val,
                        "matched": matched,
                        "reason": reason,
                    }
                )

        if "reporting_period" in ground_truth:
            expected_period = str(ground_truth["reporting_period"]).lower()
            actual_period = str(output_json.get("reporting_period", "")).lower()
            matched = expected_period in actual_period or expected_period in output_text.lower()
            accuracy_checks.append(
                {
                    "field": "reporting_period",
                    "expected": ground_truth["reporting_period"],
                    "actual": output_json.get("reporting_period"),
                    "matched": matched,
                    "reason": None if matched else "period_mismatch",
                }
            )

        expected_keywords = ground_truth.get("expected_keywords", [])
        if isinstance(expected_keywords, list):
            combined_text = (output_text + " " + str(output_json)).lower()
            for kw in expected_keywords:
                matched = str(kw).lower() in combined_text
                accuracy_checks.append(
                    {
                        "field": f"keyword:{kw}",
                        "expected": kw,
                        "actual": matched,
                        "matched": matched,
                        "reason": None if matched else "keyword_missing",
                    }
                )

        if accuracy_checks:
            accuracy_score = 100.0 * sum(1 for c in accuracy_checks if c["matched"]) / len(accuracy_checks)
        else:
            accuracy_score = 100.0 if execution.status == "completed" and (output_json or output_text) else 0.0

        # 2. Calculation correctness
        calc_checks: List[Dict[str, Any]] = []
        gt_calc = ground_truth.get("calculated_values", {})
        used_tool_names = [tc.tool_name for tc in tool_calls]
        used_python_calc = "python_calculator" in used_tool_names

        if isinstance(gt_calc, dict) and gt_calc:
            for key, expected_val in gt_calc.items():
                actual_val = _to_float(output_json.get(key))
                matched, reason = _compare_numeric(actual_val, float(expected_val), tolerance)
                calc_checks.append(
                    {
                        "field": key,
                        "expected": expected_val,
                        "actual": actual_val,
                        "matched": matched,
                        "reason": reason,
                    }
                )
            base_calc = 100.0 * sum(1 for c in calc_checks if c["matched"]) / len(calc_checks)
            if "python_calculator" in (task.required_tools or []) and not used_python_calc:
                calculation_score = max(0.0, base_calc * 0.5)
            else:
                calculation_score = base_calc
        else:
            calculation_score = 100.0 if execution.status == "completed" else 0.0

        # 3. Tool-use correctness
        required_tools = list(task.required_tools or [])
        missing_tools = [t for t in required_tools if t not in used_tool_names]
        failed_tool_calls = [tc for tc in tool_calls if tc.status != "success"]
        if required_tools:
            coverage = (len(required_tools) - len(missing_tools)) / len(required_tools)
            error_penalty = min(0.4, 0.15 * len(failed_tool_calls))
            tool_use_score = max(0.0, (coverage - error_penalty) * 100.0)
        else:
            tool_use_score = max(0.0, 100.0 - 15.0 * len(failed_tool_calls))

        # 4. Citation accuracy
        raw_citations = output_json.get("citations") if isinstance(output_json.get("citations"), list) else []
        min_citations = int(ground_truth.get("min_citations", 1))
        citation_results: List[Dict[str, Any]] = []
        for cit in raw_citations:
            if isinstance(cit, dict):
                citation_results.append(verify_single_citation(cit, tool_context))
            else:
                citation_results.append({"citation": cit, "verified": False, "reason": "Non-object citation"})

        if citation_results:
            verified_cnt = sum(1 for r in citation_results if r["verified"])
            precision = verified_cnt / len(citation_results)
            recall = min(1.0, verified_cnt / max(1, min_citations))
            citation_score = (0.65 * precision + 0.35 * recall) * 100.0
        else:
            citation_score = 0.0 if min_citations > 0 else 100.0

        # 5. Completeness
        required_keys = expected_schema.get("required_keys", [])
        missing_keys = [
            k for k in required_keys if k not in output_json or output_json.get(k) in (None, "", [])
        ]
        if required_keys:
            completeness_score = 100.0 * (len(required_keys) - len(missing_keys)) / len(required_keys)
        else:
            completeness_score = 100.0 if (output_json or len(output_text.strip()) > 30) else 0.0

        # 6. Format compliance
        expected_fmt = expected_schema.get("output_format", "json")
        format_issues: List[str] = []
        if not output_json:
            format_issues.append("Missing or unparseable structured JSON output.")
        if expected_fmt == "markdown_table":
            table_str = str(output_json.get("comparison_table") or output_text)
            if "|" not in table_str or "---" not in table_str:
                format_issues.append("Missing Markdown table formatting ('|' and '---').")
        elif expected_fmt == "memo":
            if not output_json.get("executive_summary") and "##" not in output_text:
                format_issues.append("Missing structured analytical memo sections.")

        format_compliance_score = max(0.0, 100.0 - 45.0 * len(format_issues))

        # 7. Reliability
        if execution.status == "completed":
            reliability_score = max(60.0, 100.0 - 15.0 * execution.retry_count)
        elif execution.status == "timeout":
            reliability_score = 15.0
        else:
            reliability_score = 0.0

        # 8. Efficiency (tokens & tool call efficiency)
        if execution.status != "completed":
            efficiency_score = 0.0
        else:
            token_penalty = max(0.0, (execution.total_tokens - 6000) / 150.0)
            call_penalty = max(0.0, (execution.tool_call_count - 8) * 6.0)
            efficiency_score = max(20.0, min(100.0, 100.0 - token_penalty - call_penalty))

        weighted_sum = (
            accuracy_score * weights["accuracy"]
            + calculation_score * weights["calculation"]
            + tool_use_score * weights["tool_use"]
            + citation_score * weights["citation"]
            + completeness_score * weights["completeness"]
            + format_compliance_score * weights["format_compliance"]
            + reliability_score * weights["reliability"]
            + efficiency_score * weights["efficiency"]
        )
        overall_score = round(weighted_sum / total_weight, 2)
        if not math.isfinite(overall_score):
            overall_score = 0.0

        breakdown = {
            "accuracy_checks": accuracy_checks,
            "calculation_checks": calc_checks,
            "required_tools": required_tools,
            "used_tools": used_tool_names,
            "missing_tools": missing_tools,
            "failed_tool_calls": [
                {"tool_name": tc.tool_name, "error": tc.error_message}
                for tc in failed_tool_calls
            ],
            "citation_results": citation_results,
            "missing_keys": missing_keys,
            "format_issues": format_issues,
        }

        return GradingOutcome(
            overall_score=overall_score,
            accuracy_score=round(accuracy_score, 2),
            calculation_score=round(calculation_score, 2),
            tool_use_score=round(tool_use_score, 2),
            citation_score=round(citation_score, 2),
            completeness_score=round(completeness_score, 2),
            format_compliance_score=round(format_compliance_score, 2),
            reliability_score=round(reliability_score, 2),
            efficiency_score=round(efficiency_score, 2),
            grading_weights=weights,
            detailed_breakdown=breakdown,
            passed=execution.status == "completed" and overall_score >= 70.0,
        )
