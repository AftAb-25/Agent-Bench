"""Allowlist-enforced ToolRegistry preventing arbitrary tool execution."""

from typing import Any, Dict, List

from app.tools.base import BaseTool, ToolContext, ToolResult
from app.tools.citation_verifier import CitationVerifierTool
from app.tools.file_search import FileSearchTool
from app.tools.pdf_extractor import PDFExtractorTool
from app.tools.python_calculator import PythonCalculatorTool
from app.tools.structured_output import StructuredOutputTool


class ToolRegistry:
    """Central registry of approved agent tools."""

    def __init__(self, tools: List[BaseTool] | None = None):
        self._tools: Dict[str, BaseTool] = {}
        for tool in tools or self._default_tools():
            self.register(tool)

    @staticmethod
    def _default_tools() -> List[BaseTool]:
        return [
            PDFExtractorTool(),
            PythonCalculatorTool(),
            FileSearchTool(),
            CitationVerifierTool(),
            StructuredOutputTool(),
        ]

    def register(self, tool: BaseTool) -> None:
        if not tool.name:
            raise ValueError("Tool must define a non-empty name.")
        self._tools[tool.name] = tool

    def list_names(self) -> List[str]:
        return list(self._tools.keys())

    def get_model_schemas(self) -> List[Dict[str, Any]]:
        return [t.to_model_schema() for t in self._tools.values()]

    def has_tool(self, name: str) -> bool:
        return name in self._tools

    async def execute(
        self, name: str, arguments: Dict[str, Any], context: ToolContext
    ) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(
                success=False,
                error=f"Unknown or disallowed tool '{name}'. Permitted tools: {self.list_names()}",
            )
        if not isinstance(arguments, dict):
            return ToolResult(
                success=False,
                error=f"Tool '{name}' arguments must be a JSON object.",
            )
        try:
            return await tool.execute(arguments, context)
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Unhandled error executing tool '{name}': {exc}",
            )
