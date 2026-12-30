"""Structured output generation and schema validation tool (JSON, Markdown tables, Memos)."""

import json
from typing import Any, Dict, List

from app.tools.base import BaseTool, ToolContext, ToolResult


def render_markdown_table(headers: List[str], rows: List[List[Any]]) -> str:
    if not headers:
        return ""
    header_line = "| " + " | ".join(str(h) for h in headers) + " |"
    sep_line = "| " + " | ".join("---" for _ in headers) + " |"
    body_lines = [
        "| " + " | ".join(str(cell) for cell in row) + " |"
        for row in rows
    ]
    return "\n".join([header_line, sep_line, *body_lines])


def render_analytical_memo(payload: Dict[str, Any]) -> str:
    title = payload.get("title", "Financial Analytical Memo")
    summary = payload.get("executive_summary", "")
    metrics = payload.get("key_metrics", {})
    risks = payload.get("risks", [])
    recs = payload.get("recommendations", [])
    citations = payload.get("citations", [])

    lines = [f"# {title}", "", "## Executive Summary", str(summary), ""]
    if isinstance(metrics, dict) and metrics:
        lines.append("## Key Financial Metrics")
        for k, v in metrics.items():
            lines.append(f"- **{k}**: {v}")
        lines.append("")
    if isinstance(risks, list) and risks:
        lines.append("## Key Risks")
        for r in risks:
            lines.append(f"- {r}")
        lines.append("")
    if isinstance(recs, list) and recs:
        lines.append("## Strategic Recommendations")
        for rec in recs:
            lines.append(f"- {rec}")
        lines.append("")
    if isinstance(citations, list) and citations:
        lines.append("## Citations")
        for c in citations:
            if isinstance(c, dict):
                lines.append(
                    f"- {c.get('filename') or c.get('document_id', 'doc')} (p. {c.get('page_number', '?')}): {c.get('quote', '')}"
                )
            else:
                lines.append(f"- {c}")
    return "\n".join(lines).strip()


class StructuredOutputTool(BaseTool):
    name = "structured_output"
    description = (
        "Validate and format structured output as JSON, a Markdown table, or a professional analytical memo "
        "against the task's expected schema."
    )
    parameters_schema = {
        "type": "object",
        "properties": {
            "output_format": {
                "type": "string",
                "enum": ["json", "markdown_table", "memo"],
                "description": "Desired structured format.",
            },
            "data": {
                "type": "object",
                "description": "Structured payload containing required task fields.",
            },
            "table_headers": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Column headers when output_format is 'markdown_table'.",
            },
            "table_rows": {
                "type": "array",
                "items": {"type": "array"},
                "description": "Row arrays when output_format is 'markdown_table'.",
            },
        },
        "required": ["output_format", "data"],
    }

    async def execute(self, arguments: Dict[str, Any], context: ToolContext) -> ToolResult:
        output_format = arguments.get("output_format", "json")
        data = arguments.get("data")
        if not isinstance(data, dict):
            return ToolResult(success=False, error="Argument 'data' must be a JSON object.")

        required_keys = context.expected_schema.get("required_keys", [])
        missing_keys = [k for k in required_keys if k not in data or data[k] in (None, "", [])]

        rendered = ""
        if output_format == "markdown_table":
            headers = arguments.get("table_headers") or []
            rows = arguments.get("table_rows") or []
            if headers and rows:
                rendered = render_markdown_table(headers, rows)
                data = {**data, "comparison_table": rendered}
            else:
                rendered = str(data.get("comparison_table") or json.dumps(data, indent=2))
        elif output_format == "memo":
            rendered = render_analytical_memo(data)
        else:
            rendered = json.dumps(data, indent=2)

        return ToolResult(
            success=True,
            data={
                "output_format": output_format,
                "schema_valid": len(missing_keys) == 0,
                "missing_keys": missing_keys,
                "structured_data": data,
                "rendered_output": rendered,
            },
        )
