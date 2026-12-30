"""Base tool contract, execution context, and structured result types."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class DocumentPageData:
    document_id: str
    filename: str
    page_number: int
    text: str
    has_ocr_warning: bool = False


@dataclass
class ToolContext:
    """Isolated per-execution context provided to tools (no host filesystem escape)."""

    documents: Dict[str, List[DocumentPageData]] = field(default_factory=dict)
    document_meta: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    expected_schema: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolResult:
    success: bool
    data: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_payload(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"success": self.success, "data": self.data}
        if self.error:
            payload["error"] = self.error
        return payload


class BaseTool(ABC):
    name: str = ""
    description: str = ""
    parameters_schema: Dict[str, Any] = {}

    def to_model_schema(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters_schema,
        }

    @abstractmethod
    async def execute(self, arguments: Dict[str, Any], context: ToolContext) -> ToolResult:
        """Execute the tool safely using only validated arguments and ToolContext."""
